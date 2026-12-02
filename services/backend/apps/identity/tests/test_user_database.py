"""Verify identity invariants against the configured PostgreSQL database."""

import uuid
from unittest.mock import patch

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.identity.models import User


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


class UserDatabaseTests(TestCase):
    def test_local_account_has_stable_id_and_requires_verification(self):
        user = User.objects.create_user('Owner@Example.test', TEST_PASSWORD)

        self.assertIsInstance(user.pk, uuid.UUID)
        self.assertTrue(user.check_password(TEST_PASSWORD))
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertIsNone(user.email_verified_at)
        self.assertFalse(user.is_active)
        self.assertEqual(User.objects.get_by_natural_key('owner@example.TEST'), user)

    def test_case_only_duplicate_email_is_rejected_by_postgresql(self):
        User.objects.create_user('Owner@Example.test', TEST_PASSWORD)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user('owner@example.TEST', TEST_PASSWORD)

    def test_active_user_receives_group_permission(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])

        permission = Permission.objects.get(
            content_type=ContentType.objects.get_for_model(User),
            codename='view_user',
        )
        group = Group.objects.create(name='Account viewers')
        group.permissions.add(permission)
        user.groups.add(group)

        self.assertTrue(user.has_perm('identity.view_user'))


class BootstrapDatabaseTests(TestCase):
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
