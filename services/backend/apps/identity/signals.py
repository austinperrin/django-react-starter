"""Keep account verification and session revocation in sync with identity changes."""

import uuid

from allauth.account.signals import email_confirmed, user_logged_in as account_user_logged_in
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.db.models.signals import post_delete, post_save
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


@receiver(account_user_logged_in, dispatch_uid='identity_reset_completed_password_failures')
def reset_completed_password_failures(sender, request, user, **kwargs):
    """Clear old password failures only after a completed sign-in."""
    from .services.password_failures import reset_password_failures

    reset_password_failures(user.pk)
