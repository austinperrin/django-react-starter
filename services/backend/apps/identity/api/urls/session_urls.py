"""Route session and password sign-in endpoints."""

from allauth.headless.account import views
from allauth.headless.constants import Client
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import path


def csrf_token(request):
    """Give a same-origin browser the token kept in its server-side session."""
    response = JsonResponse({'csrfToken': get_token(request)})
    response['Cache-Control'] = 'no-store'
    return response


urlpatterns = [
    path('csrf/', csrf_token, name='identity_csrf'),
    path('session/', views.SessionView.as_api_view(client=Client.BROWSER),
         name='identity_session'),
    path('login/', views.LoginView.as_api_view(client=Client.BROWSER),
         name='identity_login'),
    path('reauthenticate/',
         views.ReauthenticateView.as_api_view(client=Client.BROWSER),
         name='identity_password_reauthenticate'),
]
