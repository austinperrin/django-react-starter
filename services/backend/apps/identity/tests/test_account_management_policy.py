"""Prove role and target-attribute checks across account API actions."""

import json

from django.contrib.auth.models import Group, Permission
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from apps.identity.models import Role, RoleAssignment, User


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


@override_settings(ROOT_URLCONF='apps.identity.api.urls', IDENTITY_SUPERUSER_MFA_REQUIRED=False)
class AccountManagementPolicyTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.owner = self.account('owner@example.test')
        self.manager = self.account('manager@example.test')
        self.administrator = self.account('admin@example.test', superuser=True)
        self.client = Client(enforce_csrf_checks=True)

        permission = Permission.objects.get(
            content_type__app_label='identity', codename='manage_user',
        )
        group = Group.objects.create(name='Delegated account managers')
        group.permissions.add(permission)
        role = Role.objects.create(group=group)
        RoleAssignment.objects.create(user=self.manager, role=role)

    def account(self, email, *, superuser=False):
        create = User.objects.create_superuser if superuser else User.objects.create_user
        user = create(email, TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        return user

    def login(self, user):
        user.refresh_from_db()
        self.client.force_login(user)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def request(self, method, path, payload):
        return getattr(self.client, method)(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_anonymous_and_ordinary_accounts_cannot_use_management_routes(self):
        self.assertEqual(self.client.get('/auth/accounts/').status_code, 401)
        self.login(self.owner)
        self.assertEqual(self.client.get('/auth/accounts/').status_code, 403)
        self.assertEqual(self.client.get(
            f'/auth/accounts/{self.manager.pk}/',
        ).status_code, 403)
        self.assertEqual(self.request('post', '/auth/accounts/', {
            'email': 'created@example.test',
        }).status_code, 403)
        self.assertFalse(User.objects.filter(email='created@example.test').exists())

    def test_delegated_list_and_detail_hide_privileged_targets(self):
        direct_manager = self.account('direct-manager@example.test')
        permission = Permission.objects.get(
            content_type__app_label='identity', codename='manage_user',
        )
        direct_manager.user_permissions.add(permission)
        direct_manager.state = User.State.SUSPENDED
        direct_manager.save(update_fields=['state'])
        self.login(self.manager)
        listed = self.client.get('/auth/accounts/')
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed['Cache-Control'], 'no-store')
        self.assertEqual(
            [row['id'] for row in listed.json()['accounts']],
            [str(self.owner.pk)],
        )
        self.assertEqual(self.client.get(
            f'/auth/accounts/{self.owner.pk}/',
        ).status_code, 200)
        for target in (self.manager, self.administrator, direct_manager):
            self.assertEqual(self.client.get(
                f'/auth/accounts/{target.pk}/',
            ).status_code, 404)

    def test_delegated_create_and_update_reject_protected_fields(self):
        self.login(self.manager)
        blocked = self.request('post', '/auth/accounts/', {
            'email': 'created@example.test', 'is_superuser': True,
        })
        self.assertEqual(blocked.status_code, 400)
        created = self.request('post', '/auth/accounts/', {
            'email': 'Created@Example.test', 'username': 'created',
        })
        self.assertEqual(created.status_code, 201, created.content)
        account = User.objects.get(pk=created.json()['id'])
        self.assertEqual(account.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(account.has_usable_password())
        self.assertTrue(account.claimable)
        self.assertFalse(account.is_superuser)
        self.assertEqual(account.role_assignments.filter(enabled=True).count(), 1)

        path = f'/auth/accounts/{self.owner.pk}/'
        self.assertEqual(self.request('patch', path, {
            'username': 'safe', 'state': 'active',
        }).status_code, 400)
        self.assertEqual(self.request('patch', path, {
            'username': 'new-handle',
        }).status_code, 200)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.username, 'new-handle')
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.manager.pk}/', {
            'username': 'blocked',
        }).status_code, 404)
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.administrator.pk}/', {
            'username': 'blocked',
        }).status_code, 404)
        self.assertEqual(self.request('delete', path, {}).status_code, 405)
        self.assertEqual(self.client.patch(
            path, data=json.dumps({'username': 'csrf-bypass'}),
            content_type='application/json',
        ).status_code, 403)
        self.assertEqual(self.owner.username, 'new-handle')

    def test_list_rejects_invalid_pagination(self):
        self.login(self.manager)
        self.assertEqual(self.client.get('/auth/accounts/?offset=-1').status_code, 400)
        self.assertEqual(self.client.get('/auth/accounts/?offset=abc').status_code, 400)

    def test_superuser_can_read_privileged_accounts_but_not_delete_them(self):
        self.login(self.administrator)
        listed = self.client.get('/auth/accounts/').json()['accounts']
        self.assertEqual(len(listed), 3)
        self.assertEqual(self.client.get(
            f'/auth/accounts/{self.manager.pk}/',
        ).status_code, 200)
        self.assertEqual(self.request(
            'delete', f'/auth/accounts/{self.manager.pk}/', {},
        ).status_code, 405)

    def test_disabled_manager_role_removes_access_from_existing_session(self):
        self.login(self.manager)
        self.assertEqual(self.client.get('/auth/accounts/').status_code, 200)
        RoleAssignment.objects.filter(
            user=self.manager, role__group__name='Delegated account managers',
        ).update(enabled=False)
        self.assertEqual(self.client.get('/auth/accounts/').status_code, 403)
