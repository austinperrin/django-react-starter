"""Connect allauth account creation to project-owned identity rules."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.app_settings import EmailVerificationMethod
from allauth.account.models import EmailAddress
from allauth.account.utils import has_verified_email
from allauth.core.context import request_context
from django.db import transaction

from .models import Role, RoleAssignment, User
from .services.client_address import client_address
from .services.password_failures import (
    finish_password_attempt, reserve_password_attempt,
)


class AccountAdapter(DefaultAccountAdapter):
    """Give new local accounts the configured default role atomically."""

    def get_client_ip(self, request):
        """Use forwarded addresses only when the direct peer is trusted."""
        return client_address(request)

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        submitted_email = getattr(form, 'data', {}).get('email')
        if (
            isinstance(submitted_email, str)
            and user.email
            and submitted_email.strip().casefold() == user.email.casefold()
        ):
            user.email = submitted_email.strip()

        if not commit:
            return user

        with transaction.atomic():
            user.save()
            default_role = Role.objects.get(is_default=True)
            RoleAssignment.objects.create(user=user, role=default_role)
        return user

    def pre_authenticate(self, request, **credentials):
        """Reserve a persistent attempt after the package's rolling limit."""
        super().pre_authenticate(request, **credentials)
        request._identity_password_reservation = None
        request._identity_password_denied = False
        email = credentials.get('email')
        if not email:
            return
        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            return
        generation = reserve_password_attempt(user)
        if generation is not None:
            request._identity_password_reservation = (user.pk, generation)
        else:
            request._identity_password_denied = True

    def authenticate(self, request, **credentials):
        """Settle the reservation without resetting earlier failures."""
        user = super().authenticate(request, **credentials)
        reservation = getattr(request, '_identity_password_reservation', None)
        if reservation is not None and user is not None:
            user_id, generation = reservation
            if user.pk != user_id or not finish_password_attempt(
                user_id, generation, succeeded=True
            ):
                return None
        return user

    def authentication_failed(self, request, **credentials):
        reservation = getattr(request, '_identity_password_reservation', None)
        if reservation is not None:
            user_id, generation = reservation
            finish_password_attempt(user_id, generation, succeeded=False)

    def pre_login(self, request, user, **kwargs):
        """Allow pending accounts to enter mandatory email verification only."""
        if (
            user.state == user.State.PENDING_VERIFICATION
            and user.is_superuser
            and kwargs.get('email_verification') == EmailVerificationMethod.MANDATORY
            and not has_verified_email(user, kwargs.get('email'))
        ):
            return None
        return super().pre_login(request, user, **kwargs)

    def send_mail(self, template_prefix, email, context):
        """Deliver to the preserved spelling of a known local address."""
        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            pass
        else:
            email = user.email or email
        return super().send_mail(template_prefix, email, context)

    def send_notification_mail(self, template_prefix, user, context=None, email=None):
        """Notify the verified address after a security-method change commits."""
        notices = {
            'mfa/email/totp_activated': ('added', 'authenticator app'),
            'mfa/email/totp_deactivated': ('removed', 'authenticator app'),
            'mfa/email/webauthn_added': ('added', 'security key or passkey'),
            'mfa/email/webauthn_removed': ('removed', 'security key or passkey'),
        }
        if template_prefix not in notices:
            return super().send_notification_mail(template_prefix, user, context, email)
        address = user.email
        if not address or not EmailAddress.objects.filter(
            user=user, email__iexact=address, verified=True,
        ).exists():
            return None
        action, method = notices[template_prefix]
        def send_notice():
            with request_context(self.request):
                self.send_mail(
                    f'identity/email/security_method_{action}', address, {'method': method},
                )

        transaction.on_commit(send_notice)
        return None
