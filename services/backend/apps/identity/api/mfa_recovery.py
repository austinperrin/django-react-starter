"""Complete MFA with project-owned, single-use recovery codes."""

from allauth.account.internal.flows.login import record_authentication
from allauth.headless.base.response import AuthenticationResponse
from allauth.headless.base.views import (
    AuthenticationStageAPIView, ReauthenticationAPIView,
)
from allauth.headless.internal.restkit import inputs
from allauth.headless.internal.restkit.response import ErrorResponse
from allauth.mfa.adapter import get_adapter
from allauth.mfa.base.internal.flows import check_rate_limit
from allauth.mfa.stages import AuthenticateStage
from django.core.exceptions import ValidationError

from apps.identity.services.mfa_policy import has_enrolled_factor
from apps.identity.services.recovery_codes import redeem_recovery_code_with_limit
from apps.identity.models import SecurityEvent
from apps.identity.services.security_events import record_security_event


class RecoveryCodeInput(inputs.Input):
    code = inputs.CharField(max_length=128)


def _redeem(request, user, code, *, reauthenticated=False):
    if not has_enrolled_factor(user):
        return ErrorResponse(request, exception=get_adapter().validation_error('incorrect_code'))
    try:
        clear_rate_limit = check_rate_limit(user)
    except ValidationError as exc:
        return ErrorResponse(request, exception=exc)
    if not redeem_recovery_code_with_limit(user, code):
        record_security_event(SecurityEvent.Kind.RECOVERY_CODE_FAILED, subject_id=user.pk)
        return ErrorResponse(request, exception=get_adapter().validation_error('incorrect_code'))
    clear_rate_limit()
    record_authentication(
        request, user, 'mfa', type='recovery_codes', source='identity',
        reauthenticated=reauthenticated,
    )
    return None


class RecoveryAuthenticateView(AuthenticationStageAPIView):
    """Consume a saved code during the pending password-login stage."""

    stage_class = AuthenticateStage
    input_class = RecoveryCodeInput

    def post(self, request, *args, **kwargs):
        error = _redeem(
            request, self.stage.login.user, self.input.cleaned_data['code'],
        )
        if error:
            return error
        return self.respond_next_stage()


class RecoveryReauthenticateView(ReauthenticationAPIView):
    """Use a saved code for a fresh MFA step in an authenticated session."""

    reauthentication_method = 'mfa'
    input_class = RecoveryCodeInput

    def post(self, request, *args, **kwargs):
        error = _redeem(
            request, request.user, self.input.cleaned_data['code'],
            reauthenticated=True,
        )
        if error:
            return error
        return AuthenticationResponse(request)
