"""Expose Django-backed roles and permissions to active system administrators."""

from typing import Any

from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import AuthenticatedAPIView
from django.contrib.auth.models import Permission
from django.http import JsonResponse

from apps.identity.models import Role
from apps.identity.services.management_grants import (
    GrantError, create_role, delete_role, update_role,
)
from apps.identity.services.recent_authentication import recently_authorized_factor_change


PAGE_SIZE = 100


def _role_data(role):
    return {
        'id': role.pk,
        'name': role.group.name,
        'is_default': role.is_default,
        'requires_mfa': role.requires_mfa,
        'permission_ids': sorted(role.group.permissions.values_list('pk', flat=True)),
    }


def _role_input(data, *, create):
    allowed = {'name', 'requires_mfa', 'permission_ids'}
    if not isinstance(data, dict) or not data or set(data) - allowed or (
        create and 'name' not in data
    ):
        raise GrantError('invalid_role_fields', 400)
    parsed: dict[str, Any] = {}
    if 'name' in data:
        name = data['name']
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 150:
            raise GrantError('invalid_name', 400)
        parsed['name'] = name.strip()
    if 'requires_mfa' in data:
        if type(data['requires_mfa']) is not bool:
            raise GrantError('invalid_requires_mfa', 400)
        parsed['requires_mfa'] = data['requires_mfa']
    if 'permission_ids' in data:
        ids = data['permission_ids']
        if not isinstance(ids, list) or len(ids) > 200 or any(
            type(value) is not int or value <= 0 for value in ids
        ):
            raise GrantError('invalid_permissions', 400)
        parsed['permission_ids'] = ids
    return parsed


def _error(exc):
    return JsonResponse({'error': exc.code}, status=exc.status)


class SystemAdministratorView(AuthenticatedAPIView):
    """Guard management actions at the API before reading or changing grants."""

    def handle(self, request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            return JsonResponse({'error': 'forbidden'}, status=403)
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and not (
            recently_authorized_factor_change(request)
        ):
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)


class RolesView(SystemAdministratorView):
    def get(self, request, *args, **kwargs):
        after_text = request.GET.get('after_id', '0')
        if not after_text.isdecimal() or len(after_text) > 9:
            return JsonResponse({'error': 'invalid_after_id'}, status=400)
        roles = Role.objects.select_related('group').filter(
            pk__gt=int(after_text),
        ).order_by('pk')[:PAGE_SIZE + 1]
        items = list(roles)
        response = JsonResponse({
            'roles': [_role_data(role) for role in items[:PAGE_SIZE]],
            'next_id': items[PAGE_SIZE - 1].pk if len(items) > PAGE_SIZE else None,
        })
        response['Cache-Control'] = 'no-store'
        return response

    def post(self, request, *args, **kwargs):
        try:
            data = _role_input(self.data, create=True)
            role = create_role(
                request.user, name=data['name'],
                requires_mfa=data.get('requires_mfa', False),
                permission_ids=data.get('permission_ids', []),
            )
        except GrantError as exc:
            return _error(exc)
        return JsonResponse(_role_data(role), status=201)


class RoleView(SystemAdministratorView):
    def get(self, request, role_id, *args, **kwargs):
        role = Role.objects.select_related('group').filter(pk=role_id).first()
        if role is None:
            return JsonResponse({'error': 'not_found'}, status=404)
        response = JsonResponse(_role_data(role))
        response['Cache-Control'] = 'no-store'
        return response

    def patch(self, request, role_id, *args, **kwargs):
        try:
            data = _role_input(self.data, create=False)
            role = update_role(request.user, role_id, **data)
        except GrantError as exc:
            return _error(exc)
        return JsonResponse(_role_data(role))

    def delete(self, request, role_id, *args, **kwargs):
        try:
            delete_role(request.user, role_id)
        except GrantError as exc:
            return _error(exc)
        return JsonResponse({'status': 'deleted'})


class PermissionsView(SystemAdministratorView):
    def get(self, request, *args, **kwargs):
        queryset = Permission.objects.select_related('content_type').order_by('pk')
        app_label = request.GET.get('app_label')
        if app_label:
            queryset = queryset.filter(content_type__app_label=app_label)
        offset_text = request.GET.get('offset', '0')
        if not offset_text.isdecimal() or len(offset_text) > 9:
            return JsonResponse({'error': 'invalid_offset'}, status=400)
        offset = int(offset_text)
        items = list(queryset[offset:offset + PAGE_SIZE + 1])
        response = JsonResponse({
            'permissions': [{
                'id': permission.pk,
                'app_label': permission.content_type.app_label,
                'model': permission.content_type.model,
                'codename': permission.codename,
                'name': permission.name,
            } for permission in items[:PAGE_SIZE]],
            'next_offset': offset + PAGE_SIZE if len(items) > PAGE_SIZE else None,
        })
        response['Cache-Control'] = 'no-store'
        return response
