"""Verify allauth uses the canonical account and role lifecycle."""

from types import SimpleNamespace

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.account.signals import email_confirmed
from django.contrib.auth import authenticate
from django.test import RequestFactory
from django.utils import timezone

from apps.identity.adapters import AccountAdapter
from apps.identity.models import Role, User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


class AccountAdapterTests(TestCase):
    def setUp(self):
        self.request = RequestFactory().post('/signup/')

    def test_signup_creates_pending_account_with_default_role(self):
        adapter = get_adapter(self.request)
        self.assertIsInstance(adapter, AccountAdapter)
        form = SimpleNamespace(
            cleaned_data={'email': 'new@example.test', 'password1': TEST_PASSWORD},
            _has_phone_field=False,
        )

        user = adapter.save_user(self.request, User(), form)

        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(user.is_active)
        self.assertTrue(user.check_password(TEST_PASSWORD))
        self.assertEqual(user.role_assignments.get().role, Role.objects.get(is_default=True))

    def test_signup_without_default_role_rolls_back_account(self):
        Role.objects.filter(is_default=True).update(is_default=False)
        form = SimpleNamespace(
            cleaned_data={'email': 'new@example.test', 'password1': TEST_PASSWORD},
            _has_phone_field=False,
        )

        with self.assertRaises(Role.DoesNotExist):
            get_adapter(self.request).save_user(self.request, User(), form)

        self.assertFalse(User.objects.filter(email='new@example.test').exists())

    def test_verified_primary_email_activates_pending_bootstrap_admin(self):
        user = User.objects.create_superuser('Owner@Example.test', TEST_PASSWORD)
        email_address = EmailAddress.objects.create(
            user=user, email='owner@example.test', primary=True, verified=True
        )

        email_confirmed.send(
            sender=EmailAddress, request=self.request, email_address=email_address
        )
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertIsNotNone(user.email_verified_at)
        self.assertTrue(user.is_active)
        self.assertEqual(authenticate(username='OWNER@example.TEST', password=TEST_PASSWORD), user)

    def test_email_confirmation_does_not_activate_passwordless_account(self):
        user = User.objects.create_user('pending@example.test', None)
        email_address = EmailAddress.objects.create(
            user=user, email=user.email, primary=True, verified=True
        )
        email_confirmed.send(
            sender=EmailAddress, request=self.request, email_address=email_address
        )
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(user.has_usable_password())

    def test_other_address_cannot_activate_or_restore_suspended_account(self):
        user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        other_address = EmailAddress.objects.create(
            user=user, email='other@example.test', verified=True
        )
        email_confirmed.send(
            sender=EmailAddress, request=self.request, email_address=other_address
        )
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)

        user.state = User.State.SUSPENDED
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        primary = EmailAddress.objects.create(
            user=user, email='owner@example.test', primary=True, verified=True
        )
        email_confirmed.send(sender=EmailAddress, request=self.request, email_address=primary)
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.SUSPENDED)
