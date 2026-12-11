"""Bind WebAuthn challenges to the enrolled factor's persistent failure ceiling."""

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.headless.mfa import inputs, views
from allauth.core import context
from allauth.mfa import signals
from allauth.mfa.adapter import get_adapter as get_mfa_adapter
from allauth.mfa.base.internal.flows import check_rate_limit
from allauth.mfa.webauthn.internal import auth
from django.core.exceptions import ValidationError

from apps.identity.models import User
from apps.identity.services.factor_failures import (
    finish_factor_attempt, reserve_factor_attempt, reset_factor_failures,
)


class LimitedWebAuthnInput:
    """Count a known account's failed credential proof against that factor."""

    user: User
    cleaned_data: dict

    def record_failure(self, candidate, generation):
        finish_factor_attempt(candidate.pk, generation, succeeded=False)
        signals.authentication_failed.send(
            sender=type(candidate), request=context.request, user=self.user,
            authenticator=candidate,
            reauthentication=isinstance(self, inputs.ReauthenticateWebAuthnInput),
        )

    def clean_credential(self):
        credential = self.cleaned_data['credential']
        user = self.user
        if user is None:
            raise get_mfa_adapter().validation_error('incorrect_code')
        clear_rate_limit = check_rate_limit(user)
        if not auth.get_state():
            raise get_mfa_adapter().validation_error('incorrect_code')
        parsed = auth.parse_authentication_response(credential)
        client_data = parsed.response.client_data
        if client_data.cross_origin or client_data.top_origin is not None:
            raise get_mfa_adapter().validation_error('incorrect_code')
        candidate = auth.get_authenticator_by_credential_id(user, parsed.raw_id)
        if candidate is None:
            raise get_mfa_adapter().validation_error('incorrect_code')

        generation = reserve_factor_attempt(candidate)
        if generation is None:
            raise get_account_adapter().validation_error('too_many_login_attempts')
        try:
            authenticator = auth.complete_authentication(user, credential)
            verified = parsed.response.authenticator_data.is_user_verified()
        except ValidationError:
            self.record_failure(candidate, generation)
            raise
        except Exception:
            finish_factor_attempt(candidate.pk, generation, succeeded=True)
            raise
        if authenticator.pk != candidate.pk or not verified:
            self.record_failure(candidate, generation)
            raise get_mfa_adapter().validation_error('incorrect_code')
        if not finish_factor_attempt(candidate.pk, generation, succeeded=True):
            raise get_account_adapter().validation_error('too_many_login_attempts')
        clear_rate_limit()
        return authenticator


class AuthenticateWebAuthnInput(LimitedWebAuthnInput, inputs.AuthenticateWebAuthnInput):
    def save(self):
        super().save()
        reset_factor_failures(self.cleaned_data['credential'].pk)


class ReauthenticateWebAuthnInput(LimitedWebAuthnInput, inputs.ReauthenticateWebAuthnInput):
    pass


class AuthenticateWebAuthnView(views.AuthenticateWebAuthnView):
    input_class = {'POST': AuthenticateWebAuthnInput}


class ReauthenticateWebAuthnView(views.ReauthenticateWebAuthnView):
    input_class = {'POST': ReauthenticateWebAuthnInput}

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code < 400:
            reset_factor_failures(self.input.cleaned_data['credential'].pk)
        return response
