"""Route registration, email ownership, and account recovery."""

from allauth.headless.account import views
from allauth.headless.constants import Client
from django.urls import path

from ..claim import ClaimCompleteView, ClaimRequestView
from ..recovery import ExistingPasswordRequestView, ExistingPasswordResetView


urlpatterns = [
    path('signup/', views.SignupView.as_api_view(client=Client.BROWSER),
         name='identity_signup'),
    path('email/verify/',
         views.VerifyEmailView.as_api_view(client=Client.BROWSER),
         name='identity_verify_email'),
    path('email/resend/',
         views.ResendEmailVerificationCodeView.as_api_view(client=Client.BROWSER),
         name='identity_resend_email'),
    path('password/request/',
         ExistingPasswordRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_password_reset'),
    path('password/reset/',
         ExistingPasswordResetView.as_api_view(client=Client.BROWSER),
         name='identity_reset_password'),
    path('claim/request/',
         ClaimRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_claim'),
    path('claim/complete/',
         ClaimCompleteView.as_api_view(client=Client.BROWSER),
         name='identity_complete_claim'),
]
