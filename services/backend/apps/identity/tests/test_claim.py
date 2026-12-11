"""Verify explicit passwordless-account claiming and its denied paths."""

import json
import re
from io import BytesIO
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import caches
from django.test import Client, TestCase, override_settings

from apps.identity.models import SecurityEvent, User


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class ClaimTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        breach_lookup.start()
        self.addCleanup(breach_lookup.stop)
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post_json(self, path, data):
        return self.client.post(
            path,
            data=json.dumps(data),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def request_token(self, email):
        response = self.post_json('/auth/claim/request/', {'email': email})
        self.assertEqual(response.status_code, 200, response.content)
        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        self.assertIsNotNone(link)
        assert link is not None
        return unquote(urlsplit(link.group(0)).path.rsplit('/', 1)[-1])

    def test_claim_requires_explicit_flag_and_does_not_log_in(self):
        user = User.objects.create_user('Claim.Me@Example.test', None, claimable=True)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)

        token = self.request_token('CLAIM.ME@example.TEST')
        self.assertEqual(mail.outbox[-1].to, ['Claim.Me@Example.test'])
        self.assertNotIn(user.email, token)
        response = self.post_json('/auth/claim/complete/', {
            'token': token, 'password': TEST_PASSWORD,
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.CLAIM_COMPLETED, subject_id=user.pk,
        ).exists())

        user.refresh_from_db()
        self.assertTrue(user.check_password(TEST_PASSWORD))
        self.assertFalse(user.claimable)
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(user.role_assignments.filter(enabled=True).count(), 1)
        address = EmailAddress.objects.get(user=user)
        self.assertTrue(address.verified)
        self.assertTrue(address.primary)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post_json('/auth/claim/complete/', {
            'token': token, 'password': TEST_PASSWORD,
        }).status_code, 400)

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        signed_in = self.post_json('/auth/login/', {
            'email': 'claim.me@example.test', 'password': TEST_PASSWORD,
        })
        self.assertEqual(signed_in.status_code, 200, signed_in.content)

    def test_claimable_creation_rejects_password_and_superuser(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                'password-account@example.test', TEST_PASSWORD, claimable=True
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                'privileged-account@example.test', None, claimable=True
            )
        self.assertFalse(User.objects.exists())

    def test_claim_enforces_password_policy_before_activation(self):
        user = User.objects.create_user(
            'claimable@example.test', None, claimable=True
        )
        token = self.request_token(user.email)
        response = self.post_json('/auth/claim/complete/', {
            'token': token, 'password': 'short',
        })
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertTrue(user.claimable)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)

    def test_unknown_and_unclaimable_accounts_have_generic_response(self):
        unclaimable = User.objects.create_user('unclaimable@example.test', None)
        unknown = self.post_json('/auth/claim/request/', {'email': 'unknown@example.test'})
        existing = self.post_json('/auth/claim/request/', {'email': unclaimable.email})
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(unknown.content, existing.content)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(unclaimable.claimable)
        self.assertFalse(unclaimable.has_usable_password())

    def test_claim_link_expires_and_claimability_changes_invalidate_it(self):
        user = User.objects.create_user('claimable@example.test', None, claimable=True)
        with patch('django.core.signing.TimestampSigner.timestamp', return_value='0'):
            expired_token = self.request_token(user.email)
        self.assertEqual(self.post_json('/auth/claim/complete/', {
            'token': expired_token, 'password': TEST_PASSWORD,
        }).status_code, 400)

        caches['default'].clear()
        current_token = self.request_token(user.email)
        user.claimable = False
        user.save(update_fields=['claimable'])
        user.claimable = True
        user.save(update_fields=['claimable'])
        self.assertEqual(self.post_json('/auth/claim/complete/', {
            'token': current_token, 'password': TEST_PASSWORD,
        }).status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())

    def test_claim_requests_are_rate_limited_and_require_csrf(self):
        user = User.objects.create_user('claimable@example.test', None, claimable=True)
        denied = self.client.post(
            '/auth/claim/request/',
            data=json.dumps({'email': user.email}),
            content_type='application/json',
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(len(mail.outbox), 0)
        for _ in range(3):
            self.assertEqual(self.post_json('/auth/claim/request/', {
                'email': user.email,
            }).status_code, 200)
        self.assertEqual(self.post_json('/auth/claim/request/', {
            'email': user.email,
        }).status_code, 429)
        self.assertEqual(len(mail.outbox), 3)
