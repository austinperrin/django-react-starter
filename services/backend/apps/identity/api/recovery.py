"""Keep ordinary recovery from attaching passwords to provisioned accounts."""

from allauth.account.adapter import get_adapter
from allauth.headless.account.inputs import (
    RequestPasswordResetInput,
    ResetPasswordInput,
    ResetPasswordKeyInput,
)
from allauth.headless.account.views import RequestPasswordResetView, ResetPasswordView
from allauth.headless.internal.restkit.response import ErrorResponse

from apps.identity.models import User
from apps.identity.models import SecurityEvent
from apps.identity.services.security_events import record_security_event


class ExistingPasswordRequestInput(RequestPasswordResetInput):
    """Send ordinary reset links only for accounts with a local password."""

    def clean_email(self):
        email = super().clean_email()
        self.users: list[User] = [
            user for user in self.users if user.has_usable_password()
        ]
        return email


class ExistingPasswordResetInput(ResetPasswordInput):
    """Reject a reset token if its account has no local password."""

    def clean_key(self):
        key = super().clean_key()
        if self.user and not self.user.has_usable_password():
            raise get_adapter().validation_error('invalid_password_reset')
        return key


class ExistingPasswordResetKeyInput(ResetPasswordKeyInput):
    """Apply the same guard when a browser inspects a reset token."""

    def clean_key(self):
        key = super().clean_key()
        if self.user and not self.user.has_usable_password():
            raise get_adapter().validation_error('invalid_password_reset')
        return key


class ExistingPasswordRequestView(RequestPasswordResetView):
    input_class = ExistingPasswordRequestInput

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code < 400:
            record_security_event(SecurityEvent.Kind.PASSWORD_RESET_REQUESTED)
        return response


class ExistingPasswordResetView(ResetPasswordView):
    input_class = ExistingPasswordResetInput

    def get(self, request, *args, **kwargs):
        key = request.headers.get('X-Password-Reset-Key', '')
        checked = ExistingPasswordResetKeyInput({'key': key})
        if not checked.is_valid():
            return ErrorResponse(request, input=checked)
        return super().get(request, *args, **kwargs)
