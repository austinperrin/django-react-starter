"""Change roles and grants with actor attribution and session revocation."""

import uuid

from django.contrib.auth.models import Group, Permission
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from apps.identity.models import Role, RoleAssignment, SecurityEvent, User
from apps.identity.services.security_events import record_security_event


class GrantError(Exception):
    """Describe a denied management operation without exposing stored data."""

    def __init__(self, code: str, status: int):
        self.code = code
        self.status = status
        super().__init__(code)


def _permissions(ids):
    permissions = list(Permission.objects.filter(pk__in=ids))
    if len(permissions) != len(set(ids)):
        raise GrantError('unknown_permission', 400)
    return permissions


def _revoke_role_sessions(role):
    User.objects.filter(
        role_assignments__role=role, role_assignments__enabled=True,
    ).update(session_version=uuid.uuid4())


def _set_role_permissions(actor, role, ids):
    permissions = _permissions(ids)
    group = Group.objects.select_for_update().get(pk=role.group_id)
    existing = set(group.permissions.values_list('pk', flat=True))
    if existing == set(ids):
        return
    setattr(group, '_identity_record_role_explicitly', True)
    try:
        group.permissions.set(permissions)
    finally:
        delattr(group, '_identity_record_role_explicitly')
    record_security_event(
        SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED,
        actor_id=actor.pk, role_id=role.pk,
    )
    _revoke_role_sessions(role)


def create_role(actor, *, name, requires_mfa, permission_ids):
    """Create an unassigned role and its Django group atomically."""
    with transaction.atomic():
        try:
            group = Group.objects.create(name=name)
            role = Role.objects.create(group=group, requires_mfa=requires_mfa)
            record_security_event(
                SecurityEvent.Kind.ROLE_CREATED,
                actor_id=actor.pk, role_id=role.pk,
            )
            _set_role_permissions(actor, role, permission_ids)
        except IntegrityError as exc:
            raise GrantError('role_unavailable', 409) from exc
    return role


def update_role(actor, role_id, *, name=None, requires_mfa=None, permission_ids=None, expected=None):
    """Keep role policy, group permissions, and session revocation together."""
    try:
        with transaction.atomic():
            role = Role.objects.select_for_update().filter(pk=role_id).first()
            if role is None:
                raise GrantError('not_found', 404)
            group = Group.objects.select_for_update().get(pk=role.group_id)
            role.group = group
            if expected is not None and (
                group.name != expected['name'] or role.requires_mfa != expected['requires_mfa']
                or ('permission_ids' in expected and set(group.permissions.values_list('pk', flat=True))
                    != set(expected['permission_ids']))
            ):
                raise GrantError('stale_role', 409)
            changed = False
            if name is not None and role.group.name != name:
                group.name = name
                group.save(update_fields=['name'])
                role.group = group
                changed = True
            if requires_mfa is not None and role.requires_mfa != requires_mfa:
                role.requires_mfa = requires_mfa
                role.save(update_fields=['requires_mfa'])
                changed = True
            if changed:
                record_security_event(
                    SecurityEvent.Kind.ROLE_CHANGED,
                    actor_id=actor.pk, role_id=role.pk,
                )
                _revoke_role_sessions(role)
            if permission_ids is not None:
                _set_role_permissions(actor, role, permission_ids)
    except IntegrityError as exc:
        raise GrantError('role_unavailable', 409) from exc
    return role


def delete_role(actor, role_id, *, expected=None):
    """Preserve the default role and roles with enabled assignments."""
    with transaction.atomic():
        role = Role.objects.select_for_update().filter(pk=role_id).first()
        if role is None:
            raise GrantError('not_found', 404)
        group = Group.objects.select_for_update().get(pk=role.group_id)
        if expected is not None and (
            group.name != expected['name']
            or role.requires_mfa != expected['requires_mfa']
            or set(group.permissions.values_list('pk', flat=True)) != set(expected['permission_ids'])
        ):
            raise GrantError('stale_role', 409)
        if role.is_default or role.assignments.filter(enabled=True).exists():
            raise GrantError('role_in_use', 409)
        for assignment in role.assignments.select_for_update().filter(enabled=False):
            setattr(assignment, '_identity_record_grant_explicitly', True)
            try:
                assignment.delete()
            finally:
                delattr(assignment, '_identity_record_grant_explicitly')
        try:
            group.delete()
        except ProtectedError as exc:
            raise GrantError('role_in_use', 409) from exc
        record_security_event(
            SecurityEvent.Kind.ROLE_REMOVED,
            actor_id=actor.pk, role_id=role_id,
        )


def replace_account_roles(actor, user_id, ids, *, expected_ids=None):
    """Replace enabled role assignments without deleting historical rows."""
    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=user_id).first()
        if target is None:
            raise GrantError('not_found', 404)
        if target.pk == actor.pk:
            raise GrantError('self_lockout', 409)
        roles = list(Role.objects.filter(pk__in=ids))
        if len(roles) != len(set(ids)):
            raise GrantError('unknown_role', 400)
        desired = set(ids)
        assignments = list(RoleAssignment.objects.select_for_update().filter(user=target))
        existing = {assignment.role_id: assignment for assignment in assignments}
        if expected_ids is not None and {
            assignment.role_id for assignment in assignments if assignment.enabled
        } != set(expected_ids):
            raise GrantError('stale_roles', 409)
        for assignment in assignments:
            enabled = assignment.role_id in desired
            if assignment.enabled == enabled:
                continue
            assignment.enabled = enabled
            setattr(assignment, '_identity_record_grant_explicitly', True)
            try:
                assignment.save(update_fields=['enabled'])
            finally:
                delattr(assignment, '_identity_record_grant_explicitly')
            record_security_event(
                SecurityEvent.Kind.GRANT_ASSIGNED if enabled
                else SecurityEvent.Kind.GRANT_REMOVED,
                subject_id=target.pk, actor_id=actor.pk,
                role_id=assignment.role_id,
            )
        for role in roles:
            if role.pk in existing:
                continue
            assignment = RoleAssignment(user=target, role=role)
            setattr(assignment, '_identity_record_grant_explicitly', True)
            try:
                assignment.save()
            finally:
                delattr(assignment, '_identity_record_grant_explicitly')
            record_security_event(
                SecurityEvent.Kind.GRANT_ASSIGNED,
                subject_id=target.pk, actor_id=actor.pk, role_id=role.pk,
            )
    return target


def replace_direct_permissions(actor, user_id, ids, *, expected_ids=None):
    """Replace direct Django permissions for another account only."""
    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=user_id).first()
        if target is None:
            raise GrantError('not_found', 404)
        if target.pk == actor.pk:
            raise GrantError('self_lockout', 409)
        existing = set(target.user_permissions.values_list('pk', flat=True))
        if expected_ids is not None and existing != set(expected_ids):
            raise GrantError('stale_permissions', 409)
        permissions = _permissions(ids)
        if existing != set(ids):
            target.user_permissions.set(permissions)
            target.revoke_sessions()
            record_security_event(
                SecurityEvent.Kind.GRANT_CHANGED,
                subject_id=target.pk, actor_id=actor.pk,
            )
    return target


def set_superuser(actor, user_id, enabled, *, expected=None):
    """Promote or demote another account and invalidate old sessions."""
    with transaction.atomic():
        target = User.objects.select_for_update().filter(pk=user_id).first()
        if target is None:
            raise GrantError('not_found', 404)
        if target.pk == actor.pk:
            raise GrantError('self_lockout', 409)
        if expected is not None and target.is_superuser != expected:
            raise GrantError('stale_superuser', 409)
        if target.is_superuser != enabled:
            target.is_superuser = enabled
            target.save(update_fields=['is_superuser'])
            record_security_event(
                SecurityEvent.Kind.GRANT_CHANGED,
                subject_id=target.pk, actor_id=actor.pk,
            )
    return target
