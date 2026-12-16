"""Route account management through one server-side authorization policy."""

from allauth.headless.constants import Client
from django.urls import path

from ..authorization import GrantAuthorizationView
from ..account_management import ManagedAccountsView, ManagedAccountView
from ..grant_management import (
    AccountDirectPermissionsView, AccountRolesView, AccountSuperuserView,
)
from ..role_management import PermissionsView, RolesView, RoleView


urlpatterns = [
    path('grant-authorization/', GrantAuthorizationView.as_api_view(client=Client.BROWSER),
         name='identity_grant_authorization'),
    path('accounts/', ManagedAccountsView.as_api_view(client=Client.BROWSER),
         name='identity_managed_accounts'),
    path('accounts/<uuid:user_id>/',
         ManagedAccountView.as_api_view(client=Client.BROWSER),
         name='identity_managed_account'),
    path('accounts/<uuid:user_id>/roles/',
         AccountRolesView.as_api_view(client=Client.BROWSER),
         name='identity_account_roles'),
    path('accounts/<uuid:user_id>/permissions/',
         AccountDirectPermissionsView.as_api_view(client=Client.BROWSER),
         name='identity_account_permissions'),
    path('accounts/<uuid:user_id>/superuser/',
         AccountSuperuserView.as_api_view(client=Client.BROWSER),
         name='identity_account_superuser'),
    path('roles/', RolesView.as_api_view(client=Client.BROWSER),
         name='identity_roles'),
    path('roles/<int:role_id>/', RoleView.as_api_view(client=Client.BROWSER),
         name='identity_role'),
    path('permissions/', PermissionsView.as_api_view(client=Client.BROWSER),
         name='identity_permissions'),
]
