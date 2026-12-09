"""Authenticate accounts using explicit, currently enabled role assignments."""

from asgiref.sync import sync_to_async

from allauth.account.auth_backends import AuthenticationBackend
from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.models import Permission
from django.db.models import Exists, OuterRef, Q


class RoleBackend(AuthenticationBackend):
    """Resolve Django permissions from active role assignments on every check."""

    def _authenticate(self, request, **credentials):
        """Deny a disabled password without exposing the account in the API."""
        if request is not None and getattr(request, '_identity_password_denied', False):
            return None
        return super()._authenticate(request, **credentials)

    def _authenticate_by_email(self, email, password):
        """Use the user model's case-insensitive PostgreSQL lookup."""
        from .models import User

        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            user = None
        return self._check_password(user, password)

    def _get_group_permissions(self, user_obj):
        return Permission.objects.filter(
            group__identity_role__assignments__user=user_obj,
            group__identity_role__assignments__enabled=True,
        )

    def get_user_permissions(self, user_obj, obj=None):
        if not user_obj.is_active or obj is not None:
            return set()
        return self._permission_names(user_obj.user_permissions.all())

    def get_group_permissions(self, user_obj, obj=None):
        if not user_obj.is_active or obj is not None:
            return set()
        return self._permission_names(self._get_group_permissions(user_obj))

    def get_all_permissions(self, user_obj, obj=None):
        if not user_obj.is_active or obj is not None:
            return set()
        if user_obj.is_superuser:
            return self._permission_names(Permission.objects.all())
        return BaseBackend.get_all_permissions(self, user_obj, obj=obj)

    async def aauthenticate(self, request, username=None, password=None, **kwargs):
        return await sync_to_async(self.authenticate)(
            request, username=username, password=password, **kwargs
        )

    async def aget_user(self, user_id):
        return await sync_to_async(self.get_user)(user_id)

    async def aget_user_permissions(self, user_obj, obj=None):
        return await sync_to_async(self.get_user_permissions)(user_obj, obj=obj)

    async def aget_group_permissions(self, user_obj, obj=None):
        return await sync_to_async(self.get_group_permissions)(user_obj, obj=obj)

    async def aget_all_permissions(self, user_obj, obj=None):
        return await sync_to_async(self.get_all_permissions)(user_obj, obj=obj)

    async def ahas_perm(self, user_obj, perm, obj=None):
        return await sync_to_async(self.has_perm)(user_obj, perm, obj=obj)

    async def ahas_module_perms(self, user_obj, app_label):
        return await sync_to_async(self.has_module_perms)(user_obj, app_label)

    def with_perm(self, perm, is_active=True, include_superusers=True, obj=None):
        """Search by live assignments instead of Django's direct group relation."""
        from .models import RoleAssignment, User

        if obj is not None:
            return User.objects.none()
        if isinstance(perm, str):
            try:
                app_label, codename = perm.split('.')
            except ValueError as exc:
                raise ValueError('Permission must be app_label.codename.') from exc
            permission_filter = Q(content_type__app_label=app_label, codename=codename)
        elif isinstance(perm, Permission):
            permission_filter = Q(pk=perm.pk)
        else:
            raise TypeError('Permission must be a string or Permission instance.')

        granted = Permission.objects.filter(permission_filter).filter(
            Q(group__identity_role__assignments__user_id=OuterRef('pk'),
              group__identity_role__assignments__enabled=True)
            | Q(user=OuterRef('pk'))
        )
        enabled_role = RoleAssignment.objects.filter(user_id=OuterRef('pk'), enabled=True)
        eligible = Q(state=User.State.ACTIVE) & Q(Exists(enabled_role))
        queryset = User.objects.all()
        if is_active is True:
            queryset = queryset.filter(eligible)
        elif is_active is False:
            queryset = queryset.exclude(eligible)
        grants = Q(Exists(granted))
        if include_superusers:
            grants |= Q(is_superuser=True)
        return queryset.filter(grants).distinct()

    @staticmethod
    def _permission_names(permissions):
        return {
            f'{app_label}.{codename}'
            for app_label, codename in permissions.values_list(
                'content_type__app_label', 'codename'
            )
        }
