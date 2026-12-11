"""Keep account verification and session revocation in sync with identity changes."""

import uuid

from allauth.account.signals import (
    authentication_step_completed, email_confirmed, password_changed,
    password_reset, user_logged_in as account_user_logged_in,
)
from allauth.mfa.signals import (
    authentication_failed as mfa_authentication_failed,
    authenticator_added, authenticator_removed,
)
from django.contrib.auth.models import Group
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.utils import timezone

from .middleware.sessions import SESSION_LAST_ACTIVITY_KEY, SESSION_STARTED_KEY
from .models import Role, SecurityEvent, User
from .services.security_events import record_security_event


@receiver(user_logged_in, dispatch_uid='identity_initialize_session_limits')
def initialize_session_limits(sender, request, user, **kwargs):
    now = timezone.now().timestamp()
    request.session[SESSION_STARTED_KEY] = now
    request.session[SESSION_LAST_ACTIVITY_KEY] = now
    record_security_event(SecurityEvent.Kind.SESSION_STARTED, subject_id=user.pk)


@receiver(email_confirmed, dispatch_uid='identity_activate_verified_local_account')
def activate_verified_local_account(sender, request, email_address, **kwargs):
    """Activate only a pending account's verified local login address."""
    user = email_address.user
    if (
        email_address.verified
        and user.email
        and user.email.casefold() == email_address.email.casefold()
        and user.state == user.State.PENDING_VERIFICATION
        and user.has_usable_password()
    ):
        user.email_verified_at = timezone.now()
        user.state = user.State.ACTIVE
        user.save(update_fields=['email_verified_at', 'state'])


@receiver(post_save, sender='identity.RoleAssignment', dispatch_uid='identity_revoke_on_role_assignment_save')
@receiver(post_delete, sender='identity.RoleAssignment', dispatch_uid='identity_revoke_on_role_assignment_delete')
def revoke_sessions_after_role_assignment_change(sender, instance, **kwargs):
    """Prevent an old session from regaining access after a grant is restored."""
    from .models import User

    User.objects.using(kwargs['using']).filter(
        pk=instance.user_id, state=User.State.ACTIVE
    ).update(
        session_version=uuid.uuid4()
    )


@receiver(pre_save, sender=User, dispatch_uid='identity_capture_previous_account_state')
def capture_previous_account_state(sender, instance, using, update_fields=None, **kwargs):
    if update_fields is not None and 'state' not in update_fields:
        return
    instance._identity_previous_state = sender.objects.using(using).filter(
        pk=instance.pk,
    ).values_list('state', flat=True).first()


@receiver(post_save, sender=User, dispatch_uid='identity_record_account_state')
def record_account_state(sender, instance, created, using, update_fields=None, **kwargs):
    if getattr(instance, '_identity_record_state_explicitly', False):
        return
    if created:
        kind = SecurityEvent.Kind.ACCOUNT_CREATED
    elif update_fields is not None and 'state' not in update_fields:
        return
    elif getattr(instance, '_identity_previous_state', instance.state) == instance.state:
        return
    else:
        kind = {
            User.State.ACTIVE: SecurityEvent.Kind.ACCOUNT_ACTIVATED,
            User.State.PENDING_VERIFICATION: SecurityEvent.Kind.ACCOUNT_PENDING,
            User.State.SELF_DEACTIVATED: SecurityEvent.Kind.ACCOUNT_DEACTIVATED,
            User.State.SUSPENDED: SecurityEvent.Kind.ACCOUNT_SUSPENDED,
        }[instance.state]
    record_security_event(kind, subject_id=instance.pk, using=using)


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


@receiver(authentication_step_completed, dispatch_uid='identity_record_authentication_step')
def record_authentication_step(sender, user, method, **kwargs):
    kind: SecurityEvent.Kind | None
    if method == 'password':
        kind = SecurityEvent.Kind.AUTH_PASSWORD
    elif method == 'mfa':
        factor_type = kwargs.get('type')
        if factor_type == 'totp':
            kind = SecurityEvent.Kind.AUTH_TOTP
        elif factor_type == 'webauthn':
            kind = SecurityEvent.Kind.AUTH_WEBAUTHN
        elif factor_type == 'recovery_codes' and kwargs.get('source') == 'identity':
            kind = SecurityEvent.Kind.AUTH_RECOVERY
        else:
            kind = None
    else:
        kind = None
    if kind is not None:
        record_security_event(kind, subject_id=user.pk)


@receiver(user_login_failed, dispatch_uid='identity_record_password_failure')
def record_password_failure(sender, **kwargs):
    record_security_event(SecurityEvent.Kind.AUTH_PASSWORD_FAILED)


@receiver(mfa_authentication_failed, dispatch_uid='identity_record_factor_failure')
def record_factor_failure(sender, user, **kwargs):
    record_security_event(SecurityEvent.Kind.AUTH_FACTOR_FAILED, subject_id=user.pk)


@receiver(authenticator_added, dispatch_uid='identity_record_factor_added')
def record_factor_added(sender, user, **kwargs):
    record_security_event(SecurityEvent.Kind.FACTOR_ADDED, subject_id=user.pk)


@receiver(authenticator_removed, dispatch_uid='identity_record_factor_removed')
def record_factor_removed(sender, user, **kwargs):
    record_security_event(SecurityEvent.Kind.FACTOR_REMOVED, subject_id=user.pk)


@receiver(password_reset, dispatch_uid='identity_record_password_reset')
def record_password_reset(sender, user, **kwargs):
    record_security_event(SecurityEvent.Kind.PASSWORD_RESET, subject_id=user.pk)


@receiver(password_changed, dispatch_uid='identity_record_password_change')
def record_password_change(sender, user, **kwargs):
    record_security_event(SecurityEvent.Kind.PASSWORD_CHANGED, subject_id=user.pk)


@receiver(account_user_logged_in, dispatch_uid='identity_reset_completed_password_failures')
def reset_completed_password_failures(sender, request, user, **kwargs):
    """Clear old password failures only after a completed sign-in."""
    from .services.password_failures import reset_password_failures

    reset_password_failures(user.pk)
