"""Revoke sessions and record grant events when role assignments change."""

import uuid

from django.contrib.auth.models import Group
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from ..models import Role, SecurityEvent
from ..services.security_events import record_security_event


@receiver(post_save, sender='identity.RoleAssignment', dispatch_uid='identity_revoke_on_role_assignment_save')
@receiver(post_delete, sender='identity.RoleAssignment', dispatch_uid='identity_revoke_on_role_assignment_delete')
def revoke_sessions_after_role_assignment_change(sender, instance, **kwargs):
    """Prevent an old session from regaining access after a grant is restored."""
    from ..models import User

    User.objects.using(kwargs['using']).filter(
        pk=instance.user_id, state=User.State.ACTIVE
    ).update(
        session_version=uuid.uuid4()
    )


@receiver(post_save, sender='identity.RoleAssignment', dispatch_uid='identity_record_grant_save')
def record_grant_save(sender, instance, created, using, **kwargs):
    if getattr(instance, '_identity_record_grant_explicitly', False):
        return
    kind = SecurityEvent.Kind.GRANT_ASSIGNED if created else SecurityEvent.Kind.GRANT_CHANGED
    record_security_event(
        kind, subject_id=instance.user_id, role_id=instance.role_id, using=using,
    )


@receiver(post_delete, sender='identity.RoleAssignment', dispatch_uid='identity_record_grant_delete')
def record_grant_delete(sender, instance, using, **kwargs):
    if getattr(instance, '_identity_record_grant_explicitly', False):
        return
    record_security_event(
        SecurityEvent.Kind.GRANT_REMOVED,
        subject_id=instance.user_id, role_id=instance.role_id, using=using,
    )


@receiver(m2m_changed, sender=Group.permissions.through, dispatch_uid='identity_record_role_permissions')
def record_role_permissions(sender, instance, action, using, reverse, pk_set, **kwargs):
    if getattr(instance, '_identity_record_role_explicitly', False):
        return
    if reverse and action == 'pre_clear':
        instance._identity_role_ids_before_clear = list(
            Role.objects.using(using).filter(
                group__permissions=instance,
            ).values_list('pk', flat=True)
        )
        return
    if action not in {'post_add', 'post_remove', 'post_clear'}:
        return
    if reverse and action == 'post_clear':
        role_ids = getattr(instance, '_identity_role_ids_before_clear', [])
    elif reverse:
        role_ids = Role.objects.using(using).filter(
            group_id__in=pk_set,
        ).values_list('pk', flat=True)
    else:
        role_ids = Role.objects.using(using).filter(
            group_id=instance.pk,
        ).values_list('pk', flat=True)
    for role_id in role_ids:
        record_security_event(
            SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED, role_id=role_id, using=using,
        )
