"""Connect allauth account creation to project-owned identity rules."""

from allauth.account.adapter import DefaultAccountAdapter
from django.db import transaction

from .models import Role, RoleAssignment


class AccountAdapter(DefaultAccountAdapter):
    """Give new local accounts the configured default role atomically."""

    def save_user(self, request, user, form, commit=True):
        if not commit:
            return super().save_user(request, user, form, commit=False)

        with transaction.atomic():
            user = super().save_user(request, user, form, commit=True)
            default_role = Role.objects.get(is_default=True)
            RoleAssignment.objects.create(user=user, role=default_role)
        return user
