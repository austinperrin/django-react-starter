"""Apply managed suspension and restoration with explicit actor events."""

from allauth.account.models import EmailAddress
from django.db import transaction

from apps.identity.models import RoleAssignment, SecurityEvent, User
from apps.identity.policies.account_management import may_manage_target
from apps.identity.services.security_events import record_security_event


class ManagedStateError(Exception):
    """Return a stable API error when a requested transition is denied."""

    def __init__(self, code: str, status: int):
        self.code = code
        self.status = status
        super().__init__(code)


def change_managed_state(actor: User, user_id, requested: str) -> User:
    """Lock privileged accounts and record the authorized transition atomically."""
    with transaction.atomic():
        active_admins = list(User.objects.select_for_update().filter(
            is_superuser=True, state=User.State.ACTIVE,
            pk__in=RoleAssignment.objects.filter(enabled=True).values('user_id'),
        ).order_by('pk'))
        target = User.objects.select_for_update().filter(pk=user_id).first()
        if target is None or not may_manage_target(actor, target):
            raise ManagedStateError('not_found', 404)
        if target.pk == actor.pk:
            raise ManagedStateError('self_lockout', 409)

        if requested == User.State.SUSPENDED:
            if target.state != User.State.ACTIVE:
                raise ManagedStateError('invalid_state_change', 409)
            if target.is_superuser and len(active_admins) <= 1:
                raise ManagedStateError('last_superuser', 409)
            target.state = User.State.SUSPENDED
            event = SecurityEvent.Kind.ACCOUNT_SUSPENDED
        elif requested == User.State.ACTIVE and target.state == User.State.SUSPENDED:
            address_is_verified = bool(target.email_verified_at) and EmailAddress.objects.filter(
                user=target, email__iexact=target.email, verified=True,
            ).exists()
            target.state = (
                User.State.ACTIVE if address_is_verified
                else User.State.PENDING_VERIFICATION
            )
            event = (
                SecurityEvent.Kind.ACCOUNT_ACTIVATED
                if target.state == User.State.ACTIVE
                else SecurityEvent.Kind.ACCOUNT_PENDING
            )
        else:
            raise ManagedStateError('invalid_state_change', 409)

        setattr(target, '_identity_record_state_explicitly', True)
        try:
            target.save(update_fields=['state'])
        finally:
            delattr(target, '_identity_record_state_explicitly')
        record_security_event(event, subject_id=target.pk, actor_id=actor.pk)
        return target
