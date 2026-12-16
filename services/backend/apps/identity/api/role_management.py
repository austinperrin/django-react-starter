"""Expose Django-backed roles and permissions to active system administrators."""

from typing import Any

from django.contrib.auth.models import Permission
from django.http import JsonResponse

from apps.identity.models import Role
from apps.identity.services.management_grants import (
    GrantError, create_role, delete_role, update_role,
)

from .authorization import SystemAdministratorView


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
            raw = self.data
            expected = None
            if isinstance(raw, dict) and 'expected' in raw:
                expected = raw['expected']
                if (not isinstance(expected, dict)
                        or set(expected) not in ({'name', 'requires_mfa'},
                                                 {'name', 'requires_mfa', 'permission_ids'})
                        or not isinstance(expected['name'], str)
                        or not expected['name'] or len(expected['name']) > 150
                        or type(expected['requires_mfa']) is not bool):
                    raise GrantError('invalid_expected_role', 400)
                if 'permission_ids' in expected:
                    ids = expected['permission_ids']
                    if (not isinstance(ids, list) or len(ids) > 10000
                            or any(type(value) is not int or value <= 0 for value in ids)
                            or len(set(ids)) != len(ids)):
                        raise GrantError('invalid_expected_role', 400)
                raw = {key: value for key, value in raw.items() if key != 'expected'}
            data = _role_input(raw, create=False)
            role = update_role(request.user, role_id, expected=expected, **data)
        except GrantError as exc:
            return _error(exc)
        return JsonResponse(_role_data(role))

    def delete(self, request, role_id, *args, **kwargs):
        try:
            raw = self.data
            expected = None
            if raw:
                if not isinstance(raw, dict) or set(raw) != {'expected'}:
                    raise GrantError('invalid_expected_role', 400)
                expected = raw['expected']
                if (not isinstance(expected, dict)
                        or set(expected) != {'name', 'requires_mfa', 'permission_ids'}
                        or not isinstance(expected['name'], str)
                        or not expected['name'] or len(expected['name']) > 150
                        or type(expected['requires_mfa']) is not bool
                        or not isinstance(expected['permission_ids'], list)
                        or len(expected['permission_ids']) > 10000
                        or any(type(value) is not int or value <= 0 for value in expected['permission_ids'])
                        or len(set(expected['permission_ids'])) != len(expected['permission_ids'])):
                    raise GrantError('invalid_expected_role', 400)
            delete_role(request.user, role_id, expected=expected)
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
