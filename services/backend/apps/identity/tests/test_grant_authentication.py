"""Verify grant authorization is fresh, account-bound, and session-bound."""

from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from allauth.account.internal.flows.login import record_authentication
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.contrib.auth.models import Group
from django.core.cache import caches
from django.db import close_old_connections
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import Role, User
from apps.identity.services.recent_authentication import recently_authorized_grant_change
from apps.identity.tests.support import IdentityTestCase as TestCase, IdentityTransactionTestCase as TransactionTestCase


@override_settings(IDENTITY_SUPERUSER_MFA_REQUIRED=True, IDENTITY_GRANT_AUTHENTICATION_TIMEOUT=3600)
class GrantAuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser('admin@example.test', 'unused-password')
        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        self.factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.TOTP, data={},
        )
        self.first = SimpleNamespace(user=self.user, session={})
        self.second = SimpleNamespace(user=self.user, session={})

    def record_login(self, request):
        with patch('time.time', return_value=1000.0):
            record_authentication(request, self.user, 'password')
            record_authentication(request, self.user, 'mfa', id=self.factor.pk, type='totp')

    def test_login_proof_is_limited_to_one_session_and_one_hour(self):
        self.record_login(self.first)
        with patch('time.time', return_value=1200.0):
            self.assertTrue(recently_authorized_grant_change(self.first))
            self.assertFalse(recently_authorized_grant_change(self.second))
        with patch('time.time', return_value=4601.0):
            self.assertFalse(recently_authorized_grant_change(self.first))
            record_authentication(self.first, self.user, 'mfa', id=self.factor.pk,
                                  type='totp', reauthenticated=True)
            self.assertFalse(recently_authorized_grant_change(self.first))
            self.first.session['identity_grant_confirmation_at'] = 4601.0
            self.assertTrue(recently_authorized_grant_change(self.first))
            self.assertFalse(recently_authorized_grant_change(self.second))

    def test_password_alone_or_removed_factor_does_not_authorize_grants(self):
        with patch('time.time', return_value=1000.0):
            record_authentication(self.first, self.user, 'password')
            self.assertFalse(recently_authorized_grant_change(self.first))
        self.record_login(self.first)
        self.factor.delete()
        with patch('time.time', return_value=1200.0):
            self.assertFalse(recently_authorized_grant_change(self.first))

    def test_other_users_records_do_not_authorize_this_session(self):
        self.record_login(self.first)
        another = User.objects.create_superuser('other@example.test', 'unused-password')
        another.state = User.State.ACTIVE
        another.save(update_fields=['state'])
        self.first.user = another
        with patch('time.time', return_value=1200.0):
            self.assertFalse(recently_authorized_grant_change(self.first))



@override_settings(
    ROOT_URLCONF='apps.identity.api.urls',
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
)
class PersonalConfirmationConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_one_confirmation_cannot_authorize_two_concurrent_changes(self):
        caches['default'].clear()
        if not Role.objects.filter(is_default=True).exists():
            group, _ = Group.objects.get_or_create(name='Personal confirmation default')
            Role.objects.create(group=group, is_default=True)
        password = 'unused-password-for-session-test'
        user = User.objects.create_user('owner@example.test', password)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(user=user, email=user.email, primary=True, verified=True)
        client = Client(enforce_csrf_checks=True)
        csrf = client.get('/auth/csrf/').json()['csrfToken']
        login = client.post('/auth/login/', data=json.dumps({'email': user.email, 'password': password}),
                            content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(login.status_code, 200, login.content)
        csrf = client.get('/auth/csrf/').json()['csrfToken']
        proof = client.post('/auth/reauthenticate/', data=json.dumps({'password': password}),
                            content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(proof.status_code, 200, proof.content)
        session_cookie = client.cookies['sessionid'].value
        barrier = Barrier(2)

        def change(email):
            close_old_connections()
            try:
                browser = Client(enforce_csrf_checks=True)
                browser.cookies['sessionid'] = session_cookie
                barrier.wait(timeout=10)
                response = browser.post('/auth/email/change/request/', data=json.dumps({'email': email}),
                                        content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
                return response.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(change, ['one@example.test', 'two@example.test']))
        self.assertEqual(sorted(statuses), [200, 401])
