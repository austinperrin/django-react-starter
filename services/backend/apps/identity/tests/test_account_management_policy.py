"""Prove role and target-attribute checks across account API actions."""

import json
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth.models import Group, Permission
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from apps.identity.models import Role, RoleAssignment, SecurityEvent, User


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
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True,
        )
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
        self.assertEqual(self.client.get('/auth/roles/').status_code, 403)
        self.assertEqual(self.client.get('/auth/permissions/').status_code, 403)
        self.assertEqual(self.client.get(
            f'/auth/accounts/{self.owner.pk}/roles/',
        ).status_code, 403)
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

    def test_failed_invitation_delivery_rolls_back_new_account(self):
        self.login(self.manager)
        with patch('apps.identity.api.account_management.send_claim_link', side_effect=RuntimeError('mail unavailable')):
            with self.assertRaises(RuntimeError):
                self.request('post', '/auth/accounts/', {'email': 'created@example.test'})
        self.assertFalse(User.objects.filter(email='created@example.test').exists())

    def test_delegated_create_and_update_reject_protected_fields(self):
        self.login(self.manager)
        blocked = self.request('post', '/auth/accounts/', {
            'email': 'created@example.test', 'is_superuser': True,
        })
        self.assertEqual(blocked.status_code, 400)
        with patch('apps.identity.api.account_management.send_claim_link') as send_link:
            created = self.request('post', '/auth/accounts/', {
                'email': 'Created@Example.test', 'username': 'created',
            })
        send_link.assert_called_once()
        self.assertEqual(created.status_code, 201, created.content)
        account = User.objects.get(pk=created.json()['id'])
        self.assertEqual(account.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(account.has_usable_password())
        self.assertTrue(account.claimable)
        self.assertFalse(account.is_superuser)
        self.assertEqual(account.role_assignments.filter(enabled=True).count(), 1)

        path = f'/auth/accounts/{self.owner.pk}/'
        self.assertEqual(self.request('patch', path, {
            'username': 'safe', 'is_superuser': True,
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

    def test_delegated_manager_suspends_and_restores_only_ordinary_accounts(self):
        self.login(self.manager)
        path = f'/auth/accounts/{self.owner.pk}/'
        denied = self.request('patch', path, {'state': 'suspended'})
        self.assertNotEqual(denied.status_code, 200)
        self.assertEqual(self.request('post', '/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        suspended = self.request('patch', path, {'state': 'suspended'})
        self.assertEqual(suspended.status_code, 200, suspended.content)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.state, User.State.SUSPENDED)
        event = SecurityEvent.objects.get(
            kind=SecurityEvent.Kind.ACCOUNT_SUSPENDED, subject_id=self.owner.pk,
        )
        self.assertEqual(event.actor_id, self.manager.pk)
        self.assertEqual(self.request('patch', path, {'state': 'suspended'}).status_code, 409)
        restored = self.request('patch', path, {'state': 'active'})
        self.assertEqual(restored.status_code, 200, restored.content)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.state, User.State.ACTIVE)
        event = SecurityEvent.objects.get(
            kind=SecurityEvent.Kind.ACCOUNT_ACTIVATED,
            subject_id=self.owner.pk, actor_id=self.manager.pk,
        )
        self.assertEqual(event.actor_id, self.manager.pk)
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.administrator.pk}/', {
            'state': 'suspended',
        }).status_code, 404)

    def test_suspension_revokes_an_existing_account_session(self):
        owner_client = Client(enforce_csrf_checks=True)
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 200)
        self.login(self.manager)
        self.assertEqual(self.request('post', '/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.owner.pk}/', {
            'state': 'suspended',
        }).status_code, 200)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)

    def test_superuser_cannot_suspend_self_or_restore_self_deactivation(self):
        self.login(self.administrator)
        self.assertEqual(self.request('post', '/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.administrator.pk}/', {
            'state': 'suspended',
        }).status_code, 409)
        self.owner.state = User.State.SELF_DEACTIVATED
        self.owner.save(update_fields=['state'])
        self.assertEqual(self.request('patch', f'/auth/accounts/{self.owner.pk}/', {
            'state': 'active',
        }).status_code, 409)

    def test_unverified_suspended_account_restores_to_pending(self):
        self.owner.state = User.State.SUSPENDED
        self.owner.email_verified_at = None
        self.owner.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.filter(user=self.owner).update(verified=False)
        self.login(self.manager)
        self.assertEqual(self.request('post', '/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        restored = self.request('patch', f'/auth/accounts/{self.owner.pk}/', {
            'state': 'active',
        })
        self.assertEqual(restored.status_code, 200, restored.content)
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.state, User.State.PENDING_VERIFICATION)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ACCOUNT_PENDING,
            subject_id=self.owner.pk, actor_id=self.manager.pk,
        ).exists())
