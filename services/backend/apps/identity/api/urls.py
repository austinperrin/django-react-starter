"""Curated local account routes; mounted after all security gates are ready."""

from allauth.headless.account import views
from allauth.headless.constants import Client
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import path


def csrf_token(request):
    """Give a same-origin browser the token kept in its server-side session."""
    return JsonResponse({'csrfToken': get_token(request)})


urlpatterns = [
    path('auth/csrf/', csrf_token, name='identity_csrf'),
    path('auth/session/', views.SessionView.as_api_view(client=Client.BROWSER), name='identity_session'),
    path('auth/login/', views.LoginView.as_api_view(client=Client.BROWSER), name='identity_login'),
    path('auth/signup/', views.SignupView.as_api_view(client=Client.BROWSER), name='identity_signup'),
    path('auth/email/verify/', views.VerifyEmailView.as_api_view(client=Client.BROWSER), name='identity_verify_email'),
    path('auth/email/resend/', views.ResendEmailVerificationCodeView.as_api_view(client=Client.BROWSER), name='identity_resend_email'),
    path('auth/password/request/', views.RequestPasswordResetView.as_api_view(client=Client.BROWSER), name='identity_request_password_reset'),
    path('auth/password/reset/', views.ResetPasswordView.as_api_view(client=Client.BROWSER), name='identity_reset_password'),
]
