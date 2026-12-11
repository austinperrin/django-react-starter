"""Keep legacy package recovery codes out of local MFA challenges."""

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.core import context
from allauth.headless.mfa import inputs, views
from allauth.mfa import signals
from allauth.mfa.adapter import get_adapter
from allauth.mfa.base.internal.flows import check_rate_limit
from allauth.mfa.models import Authenticator

from apps.identity.models import User
from apps.identity.services.factor_failures import (
    finish_factor_attempt, reserve_factor_attempt, reset_factor_failures,
)


class TOTPOnlyCodeInput:
    """Validate only the encrypted TOTP factor for a code challenge."""

    user: User
    cleaned_data: dict

    def clean_code(self):
        clear_rate_limit = check_rate_limit(self.user)
        code = self.cleaned_data['code']
        authenticator = Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.TOTP,
        ).first()
        if not authenticator:
            raise get_adapter().validation_error('incorrect_code')
        generation = reserve_factor_attempt(authenticator)
        if generation is None:
            raise get_account_adapter().validation_error('too_many_login_attempts')
        try:
            valid = authenticator.wrap().validate_code(code)
        except Exception:
            finish_factor_attempt(authenticator.pk, generation, succeeded=True)
            raise
        if valid:
            if not finish_factor_attempt(authenticator.pk, generation, succeeded=True):
                raise get_account_adapter().validation_error('too_many_login_attempts')
            self.authenticator = authenticator
            clear_rate_limit()
            return code

        finish_factor_attempt(authenticator.pk, generation, succeeded=False)
        signals.authentication_failed.send(
            sender=Authenticator,
            request=context.request,
            user=self.user,
            authenticator=authenticator,
            reauthentication=isinstance(self, inputs.ReauthenticateInput),
        )
        raise get_adapter().validation_error('incorrect_code')


class TOTPAuthenticateInput(TOTPOnlyCodeInput, inputs.AuthenticateInput):
    """Accept a TOTP code in the pending login stage."""

    def save(self):
        super().save()
        reset_factor_failures(self.authenticator.pk)


class TOTPReauthenticateInput(TOTPOnlyCodeInput, inputs.ReauthenticateInput):
    """Accept a TOTP code for a fresh account assurance step."""

    def save(self):
        super().save()
        reset_factor_failures(self.authenticator.pk)


class TOTPAuthenticateView(views.AuthenticateView):
    input_class = TOTPAuthenticateInput


class TOTPReauthenticateView(views.ReauthenticateView):
    input_class = TOTPReauthenticateInput
