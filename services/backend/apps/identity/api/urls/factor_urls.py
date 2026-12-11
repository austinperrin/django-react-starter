"""Route enrolled factor management."""

from allauth.headless.constants import Client
from django.urls import path

from ..factors import (
    AuthenticatorsView, ManageRecoveryCodesView, ManageTOTPView, ManageWebAuthnView,
)


urlpatterns = [
    path('factors/',
         AuthenticatorsView.as_api_view(client=Client.BROWSER),
         name='identity_factors'),
    path('totp/', ManageTOTPView.as_api_view(client=Client.BROWSER),
         name='identity_totp_manage'),
    path('webauthn/', ManageWebAuthnView.as_api_view(client=Client.BROWSER),
         name='identity_webauthn_manage'),
    path('recovery-codes/',
         ManageRecoveryCodesView.as_api_view(client=Client.BROWSER),
         name='identity_recovery_codes_manage'),
]
