"""Route account management through one server-side authorization policy."""

from allauth.headless.constants import Client
from django.urls import path

from ..account_management import ManagedAccountsView, ManagedAccountView


urlpatterns = [
    path('accounts/', ManagedAccountsView.as_api_view(client=Client.BROWSER),
         name='identity_managed_accounts'),
    path('accounts/<uuid:user_id>/',
         ManagedAccountView.as_api_view(client=Client.BROWSER),
         name='identity_managed_account'),
]
