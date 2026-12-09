"""Initialize expiry metadata after Django rotates a login session."""

from allauth.account.signals import email_confirmed
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone

from .middleware.sessions import SESSION_LAST_ACTIVITY_KEY, SESSION_STARTED_KEY


@receiver(user_logged_in, dispatch_uid='identity_initialize_session_limits')
def initialize_session_limits(sender, request, user, **kwargs):
    now = timezone.now().timestamp()
    request.session[SESSION_STARTED_KEY] = now
    request.session[SESSION_LAST_ACTIVITY_KEY] = now


@receiver(email_confirmed, dispatch_uid='identity_activate_verified_local_account')
def activate_verified_local_account(sender, request, email_address, **kwargs):
    """Activate only a pending account's verified local login address."""
    user = email_address.user
    if (
        email_address.verified
        and user.email
        and user.email.casefold() == email_address.email.casefold()
        and user.state == user.State.PENDING_VERIFICATION
    ):
        user.email_verified_at = timezone.now()
        user.state = user.State.ACTIVE
        user.save(update_fields=['email_verified_at', 'state'])
