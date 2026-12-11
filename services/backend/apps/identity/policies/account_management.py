"""Apply role and target-attribute checks to managed account actions."""

from django.contrib.auth.models import Permission
from django.db.models import Exists, OuterRef

from apps.identity.models import RoleAssignment, User


MANAGE_USER_PERMISSION = 'identity.manage_user'


def _manager_grants():
    role_grant = RoleAssignment.objects.filter(
        user_id=OuterRef('pk'), enabled=True,
        role__group__permissions__content_type__app_label='identity',
        role__group__permissions__codename='manage_user',
    )
    direct_grant = Permission.objects.filter(
        user=OuterRef('pk'), content_type__app_label='identity',
        codename='manage_user',
    )
    return role_grant, direct_grant


def may_manage_accounts(actor: User) -> bool:
    """Require a currently active role plus superuser or delegated authority."""
    return actor.is_authenticated and actor.is_active and (
        actor.is_superuser or actor.has_perm(MANAGE_USER_PERMISSION)
    )


def visible_accounts(actor: User):
    """Filter list and detail lookups using the same target attributes."""
    if not may_manage_accounts(actor):
        return User.objects.none()
    if actor.is_superuser:
        return User.objects.all()
    role_grant, direct_grant = _manager_grants()
    return User.objects.alias(
        delegated_by_role=Exists(role_grant),
        delegated_directly=Exists(direct_grant),
    ).filter(
        is_superuser=False,
        delegated_by_role=False,
        delegated_directly=False,
    )


def may_manage_target(actor: User, target: User) -> bool:
    """Check a locked target again immediately before a mutation."""
    return visible_accounts(actor).filter(pk=target.pk).exists()
