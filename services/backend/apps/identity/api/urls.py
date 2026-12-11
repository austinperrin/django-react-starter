"""Curated local account routes; mounted after all security gates are ready."""

from allauth.headless.account import views
from allauth.headless.constants import Client
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import path

from .claim import ClaimCompleteView, ClaimRequestView
from .factors import (
    AuthenticatorsView, ManageRecoveryCodesView, ManageTOTPView, ManageWebAuthnView,
)
from .mfa import TOTPAuthenticateView, TOTPReauthenticateView
from .mfa_recovery import RecoveryAuthenticateView, RecoveryReauthenticateView
from .recovery import ExistingPasswordRequestView, ExistingPasswordResetView
from .webauthn import AuthenticateWebAuthnView, ReauthenticateWebAuthnView


def csrf_token(request):
    """Give a same-origin browser the token kept in its server-side session."""
    return JsonResponse({'csrfToken': get_token(request)})


urlpatterns = [
    path('auth/csrf/', csrf_token, name='identity_csrf'),
    path('auth/session/', views.SessionView.as_api_view(client=Client.BROWSER), name='identity_session'),
    path('auth/login/', views.LoginView.as_api_view(client=Client.BROWSER), name='identity_login'),
    path('auth/reauthenticate/', views.ReauthenticateView.as_api_view(client=Client.BROWSER), name='identity_password_reauthenticate'),
    path('auth/mfa/authenticate/', TOTPAuthenticateView.as_api_view(client=Client.BROWSER), name='identity_mfa_authenticate'),
    path('auth/mfa/reauthenticate/', TOTPReauthenticateView.as_api_view(client=Client.BROWSER), name='identity_mfa_reauthenticate'),
    path('auth/mfa/recovery/authenticate/', RecoveryAuthenticateView.as_api_view(client=Client.BROWSER), name='identity_recovery_authenticate'),
    path('auth/mfa/recovery/reauthenticate/', RecoveryReauthenticateView.as_api_view(client=Client.BROWSER), name='identity_recovery_reauthenticate'),
    path('auth/webauthn/authenticate/', AuthenticateWebAuthnView.as_api_view(client=Client.BROWSER), name='identity_webauthn_authenticate'),
    path('auth/webauthn/reauthenticate/', ReauthenticateWebAuthnView.as_api_view(client=Client.BROWSER), name='identity_webauthn_reauthenticate'),
    path('auth/factors/', AuthenticatorsView.as_api_view(client=Client.BROWSER), name='identity_factors'),
    path('auth/totp/', ManageTOTPView.as_api_view(client=Client.BROWSER), name='identity_totp_manage'),
    path('auth/webauthn/', ManageWebAuthnView.as_api_view(client=Client.BROWSER), name='identity_webauthn_manage'),
    path('auth/recovery-codes/', ManageRecoveryCodesView.as_api_view(client=Client.BROWSER), name='identity_recovery_codes_manage'),
    path('auth/signup/', views.SignupView.as_api_view(client=Client.BROWSER), name='identity_signup'),
    path('auth/email/verify/', views.VerifyEmailView.as_api_view(client=Client.BROWSER), name='identity_verify_email'),
    path('auth/email/resend/', views.ResendEmailVerificationCodeView.as_api_view(client=Client.BROWSER), name='identity_resend_email'),
    path('auth/password/request/', ExistingPasswordRequestView.as_api_view(client=Client.BROWSER), name='identity_request_password_reset'),
    path('auth/password/reset/', ExistingPasswordResetView.as_api_view(client=Client.BROWSER), name='identity_reset_password'),
    path('auth/claim/request/', ClaimRequestView.as_api_view(client=Client.BROWSER), name='identity_request_claim'),
    path('auth/claim/complete/', ClaimCompleteView.as_api_view(client=Client.BROWSER), name='identity_complete_claim'),
]
