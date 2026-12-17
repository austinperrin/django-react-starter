"""Verify identity invariants against the configured PostgreSQL database."""

import uuid
from io import BytesIO
from typing import cast

from asgiref.sync import async_to_sync
from unittest.mock import patch

from django.contrib.auth import authenticate, get_backends
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.identity.backends import RoleBackend
from apps.identity.models import Role, RoleAssignment, User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


class UserDatabaseTests(TestCase):
    def test_local_account_has_stable_id_and_requires_verification(self):
        user = User.objects.create_user('Owner@Example.test', TEST_PASSWORD)

        self.assertIsInstance(user.pk, uuid.UUID)
        self.assertTrue(user.check_password(TEST_PASSWORD))
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertIsNone(user.email_verified_at)
        self.assertFalse(user.is_active)
        self.assertEqual(user.role_assignments.count(), 1)
        self.assertEqual(user.role_assignments.get().role.group.name, 'Viewer')
        self.assertEqual(User.objects.get_by_natural_key('owner@example.TEST'), user)

    def test_case_only_duplicate_email_is_rejected_by_postgresql(self):
        User.objects.create_user('Owner@Example.test', TEST_PASSWORD)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user('owner@example.TEST', TEST_PASSWORD)

    def test_system_administrator_role_does_not_make_a_user_superuser(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        RoleAssignment.objects.create(
            user=user, role=Role.objects.get(group__name='System Administrator'),
        )
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_perm('identity.manage_user'))

    def test_active_user_receives_group_permission(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])

        permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(User),
            codename='view_user',
        )
        role = Role.objects.create(group=Group.objects.create(name='Account viewers'))
        role.group.permissions.add(permission)
        RoleAssignment.objects.create(user=user, role=role)

        self.assertTrue(user.has_perm('identity.view_user'))
        self.assertTrue(async_to_sync(user.ahas_perm)('identity.view_user'))
        self.assertIn(user, list(cast(RoleBackend, get_backends()[0]).with_perm('identity.view_user')))

        role_assignment = user.role_assignments.get(role=role)
        role_assignment.enabled = False
        role_assignment.save(update_fields=['enabled'])
        self.assertFalse(user.has_perm('identity.view_user'))
        self.assertFalse(async_to_sync(user.ahas_perm)('identity.view_user'))
        self.assertNotIn(user, list(cast(RoleBackend, get_backends()[0]).with_perm('identity.view_user')))

    def test_example_roles_have_no_permissions_and_one_default(self):
        self.assertEqual(set(Role.objects.values_list('group__name', flat=True)),
                         {'Viewer', 'Contributor', 'Manager', 'System Administrator'})
        self.assertEqual(Role.objects.count(), 4)
        self.assertEqual(Role.objects.filter(is_default=True).count(), 1)
        self.assertFalse(any(role.group.permissions.exists() for role in Role.objects.all()))
        self.assertFalse(Role.objects.filter(requires_mfa=True).exists())

    def test_account_eligibility_requires_enabled_assignment(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])

        self.assertTrue(user.is_active)
        self.assertEqual(authenticate(username=user.email, password=TEST_PASSWORD), user)

        assignment = user.role_assignments.get()
        assignment.enabled = False
        assignment.save(update_fields=['enabled'])
        self.assertFalse(user.is_active)
        self.assertIsNone(authenticate(username=user.email, password=TEST_PASSWORD))

    def test_direct_group_membership_does_not_grant_role_permission(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.save(update_fields=['state'])
        permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(User),
            codename='view_user',
        )
        group = Group.objects.create(name='Unassigned group')
        group.permissions.add(permission)
        user.groups.add(group)

        self.assertFalse(user.has_perm('identity.view_user'))


class BootstrapDatabaseTests(TestCase):
    def setUp(self):
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        breach_lookup.start()
        self.addCleanup(breach_lookup.stop)

    def test_bootstrap_creates_only_first_superuser(self):
        with patch('builtins.input', return_value='admin@example.test'):
            with patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2):
                call_command('bootstrap_admin')

        administrator = User.objects.get(email='admin@example.test')
        self.assertTrue(administrator.is_superuser)
        self.assertTrue(administrator.check_password(TEST_PASSWORD))
        self.assertEqual(administrator.state, User.State.PENDING_VERIFICATION)
        self.assertIsNone(administrator.email_verified_at)

        with patch('builtins.input', return_value='second@example.test'):
            with patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2):
                with self.assertRaisesRegex(CommandError, 'already exists'):
                    call_command('bootstrap_admin')

        self.assertEqual(User.objects.filter(is_superuser=True).count(), 1)
