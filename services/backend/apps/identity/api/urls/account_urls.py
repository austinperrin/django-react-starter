"""Route registration, email ownership, and account recovery."""

from allauth.headless.account import views
from allauth.headless.constants import Client
from django.urls import path

from ..claim import ClaimCheckView, ClaimCompleteView, ClaimRequestView
from ..email_change import EmailChangeCompleteView, EmailChangeRequestView
from ..registration import RegistrationCompleteView, RegistrationRequestView
from ..reactivation import DeactivateView, ReactivationCompleteView, ReactivationRequestView
from ..recovery import ExistingPasswordRequestView, ExistingPasswordResetView
from ..self_service import ProfileView, RecentChangePasswordView


urlpatterns = [
    path('profile/', ProfileView.as_api_view(client=Client.BROWSER),
         name='identity_profile'),
    path('deactivate/', DeactivateView.as_api_view(client=Client.BROWSER),
         name='identity_deactivate'),
    path('reactivate/request/',
         ReactivationRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_reactivation'),
    path('reactivate/complete/',
         ReactivationCompleteView.as_api_view(client=Client.BROWSER),
         name='identity_complete_reactivation'),
    path('signup/', RegistrationRequestView.as_api_view(client=Client.BROWSER),
         name='identity_signup'),
    path('signup/complete/', RegistrationCompleteView.as_api_view(client=Client.BROWSER),
         name='identity_signup_complete'),
    path('email/verify/',
         views.VerifyEmailView.as_api_view(client=Client.BROWSER),
         name='identity_verify_email'),
    path('email/resend/',
         views.ResendEmailVerificationCodeView.as_api_view(client=Client.BROWSER),
         name='identity_resend_email'),
    path('email/change/request/',
         EmailChangeRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_email_change'),
    path('email/change/complete/',
         EmailChangeCompleteView.as_api_view(client=Client.BROWSER),
         name='identity_complete_email_change'),
    path('password/request/',
         ExistingPasswordRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_password_reset'),
    path('password/reset/',
         ExistingPasswordResetView.as_api_view(client=Client.BROWSER),
         name='identity_reset_password'),
    path('password/change/',
         RecentChangePasswordView.as_api_view(client=Client.BROWSER),
         name='identity_change_password'),
    path('claim/request/',
         ClaimRequestView.as_api_view(client=Client.BROWSER),
         name='identity_request_claim'),
    path('claim/check/', ClaimCheckView.as_api_view(client=Client.BROWSER),
         name='identity_check_claim'),
    path('claim/complete/',
         ClaimCompleteView.as_api_view(client=Client.BROWSER),
         name='identity_complete_claim'),
]
