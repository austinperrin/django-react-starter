"""Record sign-in and factor activity while initializing session limits."""

from allauth.account.signals import (
    authentication_step_completed, password_changed, password_reset,
    user_logged_in as account_user_logged_in,
)
from allauth.mfa.signals import (
    authentication_failed as mfa_authentication_failed,
    authenticator_added, authenticator_removed,
)
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver
from django.utils import timezone

from ..middleware.sessions import SESSION_LAST_ACTIVITY_KEY, SESSION_STARTED_KEY
from ..models import SecurityEvent
from ..services.security_events import record_security_event


@receiver(user_logged_in, dispatch_uid='identity_initialize_session_limits')
def initialize_session_limits(sender, request, user, **kwargs):
    now = timezone.now().timestamp()
    request.session[SESSION_STARTED_KEY] = now
    request.session[SESSION_LAST_ACTIVITY_KEY] = now
    record_security_event(SecurityEvent.Kind.SESSION_STARTED, subject_id=user.pk)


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
    from ..services.password_failures import reset_password_failures

    reset_password_failures(user.pk)
