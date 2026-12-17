"""Exercise shared account limits through the unpublished browser routes."""

import json

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import caches
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class AccountLimitTests(TestCase):
    def setUp(self):
        caches['default'].clear()

    def client_at(self, address):
        client = Client(enforce_csrf_checks=True, REMOTE_ADDR=address)
        csrf = client.get('/auth/csrf/').json()['csrfToken']
        return client, csrf

    def post(self, client, csrf, path, payload):
        return client.post(
            path,
            data=json.dumps(payload),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf,
        )

    def test_signup_limit_is_shared_by_one_address_across_accounts(self):
        client, csrf = self.client_at('192.0.2.10')
        for number in range(20):
            response = self.post(client, csrf, '/auth/signup/', {
                'email': f'person{number}@example.test',
            })
            self.assertEqual(response.status_code, 200)

        response = self.post(client, csrf, '/auth/signup/', {
            'email': 'next@example.test',
        })
        self.assertEqual(response.status_code, 429)
        self.assertFalse(User.objects.exists())

    def test_recovery_limit_follows_account_across_addresses_and_email_case(self):
        user = User.objects.create_user('Owner@Example.test', 'A-long-unused-password-123')
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=user, email='owner@example.test', primary=True, verified=True
        )

        for number in range(5):
            client, csrf = self.client_at(f'192.0.2.{number + 20}')
            response = self.post(client, csrf, '/auth/password/request/', {
                'email': 'OWNER@example.TEST' if number % 2 else 'owner@example.test',
            })
            self.assertEqual(response.status_code, 200, response.content)

        self.assertEqual(len(mail.outbox), 5)
        client, csrf = self.client_at('192.0.2.30')
        blocked = self.post(client, csrf, '/auth/password/request/', {
            'email': 'Owner@Example.Test',
        })
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(len(mail.outbox), 5)

    def test_failed_login_limit_follows_account_across_addresses(self):
        user = User.objects.create_user('Owner@Example.test', 'A-long-unused-password-123')
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=user, email='owner@example.test', primary=True, verified=True
        )

        for number in range(5):
            client, csrf = self.client_at(f'192.0.2.{number + 40}')
            response = self.post(client, csrf, '/auth/login/', {
                'email': 'OWNER@example.TEST' if number % 2 else 'owner@example.test',
                'password': 'incorrect',
            })
            self.assertEqual(response.status_code, 400, response.content)

        client, csrf = self.client_at('192.0.2.50')
        blocked = self.post(client, csrf, '/auth/login/', {
            'email': 'Owner@Example.Test', 'password': 'incorrect',
        })
        self.assertEqual(blocked.status_code, 400)
        self.assertIn(b'too_many_login_attempts', blocked.content)
