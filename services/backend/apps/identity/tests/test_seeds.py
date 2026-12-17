"""Verify identity setup is repeatable and respects existing configuration."""

from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import TestCase

from apps.identity.models import Role


class IdentitySeedTests(TestCase):
    def test_seed_is_repeatable_and_creates_a_default(self):
        call_command('seed_identity', verbosity=0)
        call_command('seed_identity', verbosity=0)
        self.assertEqual(Role.objects.count(), 4)
        self.assertEqual(Role.objects.get(is_default=True).group.name, 'Viewer')
        self.assertFalse(Role.objects.filter(group__permissions__isnull=False).exists())

    def test_seed_preserves_existing_default_and_role_configuration(self):
        custom = Role.objects.create(group=Group.objects.create(name='Custom'), is_default=True)
        viewer = Role.objects.create(group=Group.objects.create(name='Viewer'), requires_mfa=True)
        permission = Permission.objects.get(
            codename='view_user', content_type__app_label='identity'
        )
        viewer.group.permissions.add(permission)
        call_command('seed_identity', verbosity=0)
        viewer.refresh_from_db()
        self.assertEqual(Role.objects.get(is_default=True), custom)
        self.assertTrue(viewer.requires_mfa)
        self.assertTrue(viewer.group.permissions.filter(pk=permission.pk).exists())
