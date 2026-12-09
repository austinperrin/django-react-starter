"""Connect allauth account creation to project-owned identity rules."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.app_settings import EmailVerificationMethod
from allauth.account.utils import has_verified_email
from django.db import transaction

from .models import Role, RoleAssignment, User


class AccountAdapter(DefaultAccountAdapter):
    """Give new local accounts the configured default role atomically."""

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

    def pre_login(self, request, user, **kwargs):
        """Allow pending accounts to enter mandatory email verification only."""
        if (
            user.state == user.State.PENDING_VERIFICATION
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
