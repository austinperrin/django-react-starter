"""Expose privileged role, direct-permission, and superuser changes."""

from django.http import JsonResponse

from apps.identity.models import RoleAssignment, User
from apps.identity.services.management_grants import (
    GrantError, replace_account_roles, replace_direct_permissions, set_superuser,
)

from .authorization import SystemAdministratorView


def _ids(data, field):
    if not isinstance(data, dict) or set(data) != {field}:
        raise GrantError('invalid_grant_fields', 400)
    ids = data[field]
    if not isinstance(ids, list) or len(ids) > 200 or any(
        type(value) is not int or value <= 0 for value in ids
    ):
        raise GrantError('invalid_grant_ids', 400)
    return ids


def _target(user_id):
    target = User.objects.filter(pk=user_id).first()
    if target is None:
        raise GrantError('not_found', 404)
    return target


def _error(exc):
    return JsonResponse({'error': exc.code}, status=exc.status)


class AccountRolesView(SystemAdministratorView):
    def get(self, request, user_id, *args, **kwargs):
        try:
            _target(user_id)
        except GrantError as exc:
            return _error(exc)
        rows = RoleAssignment.objects.filter(user_id=user_id).order_by('role_id')
        response = JsonResponse({'roles': list(rows.values('role_id', 'enabled'))})
        response['Cache-Control'] = 'no-store'
        return response

    def put(self, request, user_id, *args, **kwargs):
        try:
            data = self.data
            expected = None
            if isinstance(data, dict) and set(data) == {'role_ids', 'expected_role_ids'}:
                expected = _ids({'role_ids': data['expected_role_ids']}, 'role_ids')
                data = {'role_ids': data['role_ids']}
            ids = _ids(data, 'role_ids')
            replace_account_roles(request.user, user_id, ids, expected_ids=expected)
        except GrantError as exc:
            return _error(exc)
        return self.get(request, user_id)


class AccountDirectPermissionsView(SystemAdministratorView):
    def get(self, request, user_id, *args, **kwargs):
        try:
            target = _target(user_id)
        except GrantError as exc:
            return _error(exc)
        response = JsonResponse({
            'permission_ids': sorted(target.user_permissions.values_list('pk', flat=True)),
        })
        response['Cache-Control'] = 'no-store'
        return response

    def put(self, request, user_id, *args, **kwargs):
        try:
            data = self.data
            expected = None
            if isinstance(data, dict) and set(data) == {'permission_ids', 'expected_permission_ids'}:
                expected = _ids({'permission_ids': data['expected_permission_ids']}, 'permission_ids')
                data = {'permission_ids': data['permission_ids']}
            ids = _ids(data, 'permission_ids')
            replace_direct_permissions(request.user, user_id, ids, expected_ids=expected)
        except GrantError as exc:
            return _error(exc)
        return self.get(request, user_id)


class AccountSuperuserView(SystemAdministratorView):
    def put(self, request, user_id, *args, **kwargs):
        data = self.data
        if (
            not isinstance(data, dict)
            or set(data) not in ({'is_superuser'}, {'is_superuser', 'expected_is_superuser'})
            or type(data['is_superuser']) is not bool
            or ('expected_is_superuser' in data and type(data['expected_is_superuser']) is not bool)
        ):
            return JsonResponse({'error': 'invalid_grant_fields'}, status=400)
        try:
            target = set_superuser(request.user, user_id, data['is_superuser'],
                                   expected=data.get('expected_is_superuser'))
        except GrantError as exc:
            return _error(exc)
        return JsonResponse({
            'id': str(target.pk), 'is_superuser': target.is_superuser,
        })
