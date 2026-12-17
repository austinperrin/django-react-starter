"""Verify role and grant management through the curated browser API."""

import json

from django.contrib.auth.models import Permission
from django.core.cache import caches
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import Role, RoleAssignment, SecurityEvent, User
from apps.identity.tests.support import IdentityTestCase as TestCase


PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


@override_settings(ROOT_URLCONF='apps.identity.api.urls', IDENTITY_SUPERUSER_MFA_REQUIRED=False)
class ManagementGrantTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.admin = self.account('admin@example.test', superuser=True)
        self.owner = self.account('owner@example.test')
        self.client = Client(enforce_csrf_checks=True)
        self.permission = Permission.objects.get(
            content_type__app_label='identity', codename='manage_user',
        )

    def account(self, email, *, superuser=False):
        create = User.objects.create_superuser if superuser else User.objects.create_user
        user = create(email, PASSWORD)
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

    def reauthenticate(self):
        response = self.request('post', '/auth/reauthenticate/', {
            'password': PASSWORD,
        })
        self.assertEqual(response.status_code, 200, response.content)
        authorized = self.request('post', '/auth/grant-authorization/', {})
        self.assertEqual(authorized.status_code, 200, authorized.content)

    def test_grant_confirmation_cannot_be_reused_for_a_personal_change(self):
        self.login(self.admin)
        self.reauthenticate()
        response = self.request('post', '/auth/email/change/request/', {'email': 'new-admin@example.test'})
        self.assertEqual(response.status_code, 401, response.content)
        created = self.request('post', '/auth/roles/', {'name': 'Auditors'})
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(self.request('post', '/auth/grant-authorization/', {}).status_code, 401)

    def test_role_management_requires_superuser_and_fresh_proof(self):
        self.assertEqual(self.client.get('/auth/roles/').status_code, 401)
        self.login(self.owner)
        self.assertEqual(self.client.get('/auth/roles/').status_code, 403)
        self.assertEqual(self.request('post', '/auth/roles/', {
            'name': 'Auditors',
        }).status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get('/auth/roles/').status_code, 200)
        self.assertEqual(self.client.get('/auth/permissions/').status_code, 200)
        self.assertNotEqual(self.request('post', '/auth/roles/', {
            'name': 'Auditors',
        }).status_code, 201)
        self.reauthenticate()
        created = self.request('post', '/auth/roles/', {
            'name': 'Auditors', 'permission_ids': [self.permission.pk],
            'requires_mfa': True,
        })
        self.assertEqual(created.status_code, 201, created.content)
        role = Role.objects.get(pk=created.json()['id'])
        self.assertEqual(role.group.name, 'Auditors')
        self.assertTrue(role.requires_mfa)
        self.assertEqual(created.json()['permission_ids'], [self.permission.pk])
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_CREATED, role_id=role.pk,
            actor_id=self.admin.pk,
        ).exists())
        self.assertEqual(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED,
            role_id=role.pk, actor_id=self.admin.pk,
        ).count(), 1)

    def test_role_update_and_delete_protect_default_and_assigned_roles(self):
        self.login(self.admin)
        self.reauthenticate()
        created = self.request('post', '/auth/roles/', {'name': 'Reviewers'})
        self.assertEqual(created.status_code, 201, created.content)
        role_id = created.json()['id']
        changed = self.request('patch', f'/auth/roles/{role_id}/', {
            'name': 'Reviewers updated', 'requires_mfa': True,
            'permission_ids': [self.permission.pk],
        })
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()['name'], 'Reviewers updated')
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_CHANGED, role_id=role_id,
            actor_id=self.admin.pk,
        ).exists())
        default_id = Role.objects.get(is_default=True).pk
        self.assertEqual(self.request('delete', f'/auth/roles/{default_id}/', {}).status_code, 409)
        RoleAssignment.objects.create(user=self.owner, role_id=role_id)
        self.assertEqual(self.request('delete', f'/auth/roles/{role_id}/', {}).status_code, 409)
        assignment = RoleAssignment.objects.get(user=self.owner, role_id=role_id)
        assignment.enabled = False
        assignment.save(update_fields=['enabled'])
        deleted = self.request('delete', f'/auth/roles/{role_id}/', {})
        self.assertEqual(deleted.status_code, 200, deleted.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_REMOVED, role_id=role_id,
            actor_id=self.admin.pk,
        ).exists())

    def test_role_edit_rejects_stale_expected_values(self):
        self.login(self.admin)
        self.reauthenticate()
        role = Role.objects.get(group__name='Manager')
        path = f'/auth/roles/{role.pk}/'
        first = self.request('patch', path, {
            'name': 'Team Manager', 'requires_mfa': True,
            'expected': {'name': 'Manager', 'requires_mfa': False},
        })
        self.assertEqual(first.status_code, 200, first.content)
        stale = self.request('patch', path, {
            'name': 'Other Manager', 'requires_mfa': False,
            'expected': {'name': 'Manager', 'requires_mfa': False},
        })
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_role')
        role.refresh_from_db()
        self.assertEqual(role.group.name, 'Team Manager')
        self.assertTrue(role.requires_mfa)
        malformed = self.request('patch', path, {
            'name': 'Other', 'expected': {'name': 'Team Manager'},
        })
        self.assertEqual(malformed.status_code, 400)

    def test_role_permission_update_rejects_stale_grants(self):
        self.login(self.admin)
        self.reauthenticate()
        role = Role.objects.get(group__name='Contributor')
        path = f'/auth/roles/{role.pk}/'
        expected = {'name': 'Contributor', 'requires_mfa': False, 'permission_ids': []}
        first = self.request('patch', path, {
            'permission_ids': [self.permission.pk], 'expected': expected,
        })
        self.assertEqual(first.status_code, 200, first.content)
        stale = self.request('patch', path, {'permission_ids': [], 'expected': expected})
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_role')
        self.assertEqual(list(role.group.permissions.values_list('pk', flat=True)), [self.permission.pk])
        malformed = self.request('patch', path, {
            'permission_ids': [], 'expected': {**expected, 'permission_ids': [True]},
        })
        self.assertEqual(malformed.status_code, 400)

    def test_role_deletion_rejects_changes_to_reviewed_details(self):
        self.login(self.admin)
        self.reauthenticate()
        created = self.request('post', '/auth/roles/', {'name': 'Reviewers'})
        role_id = created.json()['id']
        path = f'/auth/roles/{role_id}/'
        expected = {'name': 'Reviewers', 'requires_mfa': False, 'permission_ids': []}
        changed = self.request('patch', path, {'permission_ids': [self.permission.pk]})
        self.assertEqual(changed.status_code, 200, changed.content)
        stale = self.request('delete', path, {'expected': expected})
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_role')
        self.assertTrue(Role.objects.filter(pk=role_id).exists())
        expected['permission_ids'] = [self.permission.pk]
        deleted = self.request('delete', path, {'expected': expected})
        self.assertEqual(deleted.status_code, 200, deleted.content)
        self.assertFalse(Role.objects.filter(pk=role_id).exists())

    def test_role_replacement_rejects_stale_expected_assignments(self):
        self.login(self.admin)
        self.reauthenticate()
        default_id = Role.objects.get(is_default=True).pk
        other = Role.objects.exclude(is_default=True).first()
        assert other is not None
        path = f'/auth/accounts/{self.owner.pk}/roles/'
        stale = self.request('put', path, {
            'role_ids': [default_id, other.pk], 'expected_role_ids': [],
        })
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_roles')
        self.assertEqual(list(RoleAssignment.objects.filter(
            user=self.owner, enabled=True,
        ).values_list('role_id', flat=True)), [default_id])
        updated = self.request('put', path, {
            'role_ids': [default_id, other.pk], 'expected_role_ids': [default_id],
        })
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(set(RoleAssignment.objects.filter(
            user=self.owner, enabled=True,
        ).values_list('role_id', flat=True)), {default_id, other.pk})

    def test_direct_permission_update_rejects_stale_grants(self):
        self.login(self.admin)
        self.reauthenticate()
        path = f'/auth/accounts/{self.owner.pk}/permissions/'
        first = self.request('put', path, {
            'permission_ids': [self.permission.pk], 'expected_permission_ids': [],
        })
        self.assertEqual(first.status_code, 200, first.content)
        stale = self.request('put', path, {'permission_ids': [], 'expected_permission_ids': []})
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_permissions')
        self.assertEqual(list(self.owner.user_permissions.values_list('pk', flat=True)), [self.permission.pk])
        invalid = self.request('put', path, {
            'permission_ids': [], 'expected_permission_ids': [True],
        })
        self.assertEqual(invalid.status_code, 400)

    def test_role_and_direct_grants_revoke_target_session(self):
        owner_client = Client()
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 200)
        self.login(self.admin)
        self.reauthenticate()
        role = Role.objects.exclude(is_default=True).first()
        assert role is not None
        assigned = self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', {
            'role_ids': [Role.objects.get(is_default=True).pk, role.pk],
        })
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)
        self.assertEqual(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_ASSIGNED,
            subject_id=self.owner.pk, role_id=role.pk,
            actor_id=self.admin.pk,
        ).count(), 1)
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 200)
        changed = self.request('put', f'/auth/accounts/{self.owner.pk}/permissions/', {
            'permission_ids': [self.permission.pk],
        })
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()['permission_ids'], [self.permission.pk])
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_CHANGED,
            subject_id=self.owner.pk, actor_id=self.admin.pk,
            role_id__isnull=True,
        ).exists())
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        removed = self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', {
            'role_ids': [Role.objects.get(is_default=True).pk],
        })
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_REMOVED,
            subject_id=self.owner.pk, role_id=role.pk, actor_id=self.admin.pk,
        ).exists())

    def test_self_grants_are_denied_and_promotion_revokes_session(self):
        owner_client = Client()
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.login(self.admin)
        self.reauthenticate()
        self.assertEqual(self.request('put', f'/auth/accounts/{self.admin.pk}/roles/', {
            'role_ids': [],
        }).status_code, 409)
        self.assertEqual(self.request('put', f'/auth/accounts/{self.admin.pk}/permissions/', {
            'permission_ids': [],
        }).status_code, 409)
        self.assertEqual(self.request('put', f'/auth/accounts/{self.admin.pk}/superuser/', {
            'is_superuser': False,
        }).status_code, 409)
        promoted = self.request('put', f'/auth/accounts/{self.owner.pk}/superuser/', {
            'is_superuser': True,
        })
        self.assertEqual(promoted.status_code, 200, promoted.content)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.is_superuser)

    def test_superuser_change_rejects_stale_status(self):
        self.login(self.admin)
        self.reauthenticate()
        path = f'/auth/accounts/{self.owner.pk}/superuser/'
        promoted = self.request('put', path, {
            'is_superuser': True, 'expected_is_superuser': False,
        })
        self.assertEqual(promoted.status_code, 200, promoted.content)
        stale = self.request('put', path, {
            'is_superuser': False, 'expected_is_superuser': False,
        })
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()['error'], 'stale_superuser')
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.is_superuser)
        invalid = self.request('put', path, {
            'is_superuser': False, 'expected_is_superuser': 'true',
        })
        self.assertEqual(invalid.status_code, 400)

    def test_role_policy_change_revokes_assigned_sessions(self):
        self.login(self.admin)
        self.reauthenticate()
        created = self.request('post', '/auth/roles/', {'name': 'Operators'})
        self.assertEqual(created.status_code, 201)
        role_id = created.json()['id']
        self.assertEqual(self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', {
            'role_ids': [Role.objects.get(is_default=True).pk, role_id],
        }).status_code, 200)
        owner_client = Client()
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 200)
        changed = self.request('patch', f'/auth/roles/{role_id}/', {
            'permission_ids': [self.permission.pk],
        })
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)

    def test_removing_last_role_denies_an_existing_account_session(self):
        owner_client = Client()
        self.owner.refresh_from_db()
        owner_client.force_login(self.owner)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 200)

        self.login(self.admin)
        self.reauthenticate()
        removed = self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', {
            'role_ids': [],
        })
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertEqual(owner_client.get('/auth/profile/').status_code, 401)
        self.owner.refresh_from_db()
        self.assertFalse(self.owner.is_active)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_REMOVED,
            subject_id=self.owner.pk, actor_id=self.admin.pk,
        ).exists())

    def test_invalid_grants_and_missing_csrf_do_not_change_state(self):
        self.login(self.admin)
        self.reauthenticate()
        role_count = Role.objects.count()
        self.assertEqual(self.request('post', '/auth/roles/', [
            {'name': 'Invalid'},
        ]).status_code, 400)
        self.assertEqual(self.request('post', '/auth/roles/', {
            'name': 'Invalid', 'permission_ids': [999999],
        }).status_code, 400)
        self.assertEqual(Role.objects.count(), role_count)
        self.assertEqual(self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', [
            {'role_ids': []},
        ]).status_code, 400)
        self.assertEqual(self.request('put', f'/auth/accounts/{self.owner.pk}/roles/', {
            'role_ids': [999999],
        }).status_code, 400)
        self.assertEqual(self.request('put',
            f'/auth/accounts/{self.owner.pk}/superuser/',
            [{'is_superuser': True}],
        ).status_code, 400)
        self.assertEqual(self.client.put(
            f'/auth/accounts/{self.owner.pk}/permissions/',
            data=json.dumps({'permission_ids': [self.permission.pk]}),
            content_type='application/json',
        ).status_code, 403)
