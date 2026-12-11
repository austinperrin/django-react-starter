"""Route second-factor challenges and fresh authentication proofs."""

from allauth.headless.constants import Client
from django.urls import path

from ..mfa import TOTPAuthenticateView, TOTPReauthenticateView
from ..mfa_recovery import RecoveryAuthenticateView, RecoveryReauthenticateView
from ..webauthn import AuthenticateWebAuthnView, ReauthenticateWebAuthnView


urlpatterns = [
    path('mfa/authenticate/',
         TOTPAuthenticateView.as_api_view(client=Client.BROWSER),
         name='identity_mfa_authenticate'),
    path('mfa/reauthenticate/',
         TOTPReauthenticateView.as_api_view(client=Client.BROWSER),
         name='identity_mfa_reauthenticate'),
    path('mfa/recovery/authenticate/',
         RecoveryAuthenticateView.as_api_view(client=Client.BROWSER),
         name='identity_recovery_authenticate'),
    path('mfa/recovery/reauthenticate/',
         RecoveryReauthenticateView.as_api_view(client=Client.BROWSER),
         name='identity_recovery_reauthenticate'),
    path('webauthn/authenticate/',
         AuthenticateWebAuthnView.as_api_view(client=Client.BROWSER),
         name='identity_webauthn_authenticate'),
    path('webauthn/reauthenticate/',
         ReauthenticateWebAuthnView.as_api_view(client=Client.BROWSER),
         name='identity_webauthn_reauthenticate'),
]
