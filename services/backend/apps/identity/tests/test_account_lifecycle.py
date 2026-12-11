"""Exercise selected browser account journeys before publishing their routes."""

import hashlib
import json
import re
from io import BytesIO
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str
from django.core import mail
from django.core.cache import caches
from django.contrib.auth.tokens import default_token_generator
from django.test import Client, TestCase, override_settings

from apps.identity.models import SecurityEvent, User


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class AccountLifecycleTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        self.breach_lookup = breach_lookup.start()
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

    def test_signup_creates_pending_account_and_sends_preserved_address(self):
        response = self.post_json('/auth/signup/', {
            'email': 'New.User@Example.test',
            'password': TEST_PASSWORD,
        })

        self.assertEqual(response.status_code, 401)
        user = User.objects.get()
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertEqual(user.role_assignments.filter(enabled=True).count(), 1)
        self.assertEqual(user.email, 'New.User@Example.test')
        self.assertEqual(EmailAddress.objects.get(user=user).email, 'new.user@example.test')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['New.User@Example.test'])

    def test_compromised_password_is_rejected_before_account_creation(self):
        digest = hashlib.sha1(TEST_PASSWORD.encode(), usedforsecurity=False).hexdigest().upper()
        self.breach_lookup.side_effect = lambda *args, **kwargs: BytesIO(
            f'{digest[5:]}:5\n'.encode()
        )
        response = self.post_json('/auth/signup/', {
            'email': 'new@example.test', 'password': TEST_PASSWORD,
        })

        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(User.objects.exists())

    def test_verification_then_case_insensitive_sign_in_and_sign_out(self):
        self.post_json('/auth/signup/', {
            'email': 'New.User@Example.test',
            'password': TEST_PASSWORD,
        })
        user = User.objects.get()
        match = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[0].body))
        self.assertIsNotNone(match)
        assert match is not None
        key = match.group(1)

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/email/verify/', {'key': key})
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertEqual(user.email, 'New.User@Example.test')
        self.assertIsNotNone(user.email_verified_at)

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/login/', {
            'email': 'NEW.USER@example.TEST',
            'password': TEST_PASSWORD,
        })
        self.assertLess(response.status_code, 400, response.content)
        response = self.client.get('/auth/session/')
        self.assertLess(response.status_code, 400, response.content)
        self.assertEqual(response.json()['data']['user']['email'], 'New.User@Example.test')

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_verification_resend_replaces_code_and_requires_pending_session(self):
        self.assertEqual(self.post_json('/auth/email/resend/', {}).status_code, 409)
        self.post_json('/auth/signup/', {
            'email': 'New.User@Example.test',
            'password': TEST_PASSWORD,
        })
        first = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[0].body))
        self.assertIsNotNone(first)
        response = self.post_json('/auth/email/resend/', {})
        self.assertEqual(response.status_code, 429)
        caches['default'].clear()  # Simulate the end of allauth's resend cooldown.
        response = self.post_json('/auth/email/resend/', {})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[-1].to, ['New.User@Example.test'])
        latest = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[-1].body))
        self.assertIsNotNone(latest)
        assert latest is not None
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/email/verify/', {'key': latest.group(1)})
        self.assertEqual(response.status_code, 200, response.content)

    def test_password_recovery_has_generic_request_and_changes_password(self):
        self.post_json('/auth/signup/', {
            'email': 'New.User@Example.test',
            'password': TEST_PASSWORD,
        })
        code = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[0].body))
        assert code is not None
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.post_json('/auth/email/verify/', {'key': code.group(1)})
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

        unknown = self.post_json('/auth/password/request/', {'email': 'nobody@example.test'})
        known = self.post_json('/auth/password/request/', {'email': 'NEW.USER@example.TEST'})
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(known.status_code, 200)
        self.assertEqual(unknown.content, known.content)
        self.assertEqual(len(mail.outbox), 3)
        self.assertEqual(mail.outbox[-1].to, ['New.User@Example.test'])
        url = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        self.assertIsNotNone(url)
        assert url is not None
        key = unquote(urlsplit(url.group(0)).path.rsplit('/', 1)[-1])
        new_password = 'Rd7!wP4#kM2sV8qT6@zN9bL3'
        digest = hashlib.sha1(new_password.encode(), usedforsecurity=False).hexdigest().upper()
        self.breach_lookup.side_effect = lambda *args, **kwargs: BytesIO(
            f'{digest[5:]}:2\n'.encode()
        )
        rejected = self.post_json('/auth/password/reset/', {
            'key': key, 'password': new_password,
        })
        self.assertEqual(rejected.status_code, 400, rejected.content)
        self.assertTrue(User.objects.get().check_password(TEST_PASSWORD))
        self.breach_lookup.side_effect = lambda *args, **kwargs: BytesIO(
            b'0' * 35 + b':0\n'
        )
        response = self.post_json('/auth/password/reset/', {
            'key': key, 'password': new_password,
        })
        self.assertEqual(response.status_code, 401, response.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.PASSWORD_RESET, subject_id=User.objects.get().pk,
        ).exists())
        user = User.objects.get()
        self.assertTrue(user.check_password(new_password))
        self.assertFalse(user.check_password(TEST_PASSWORD))

    def test_pending_and_suspended_accounts_cannot_sign_in(self):
        self.post_json('/auth/signup/', {
            'email': 'New.User@Example.test',
            'password': TEST_PASSWORD,
        })
        caches['default'].clear()
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/login/', {
            'email': 'new.user@example.test', 'password': TEST_PASSWORD,
        })
        self.assertEqual(response.status_code, 401, response.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        user = User.objects.get()
        user.state = User.State.SUSPENDED
        user.save(update_fields=['state'])
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/login/', {
            'email': 'new.user@example.test', 'password': TEST_PASSWORD,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_passwordless_account_cannot_use_ordinary_recovery(self):
        user = User.objects.create_user('passwordless@example.test', None)
        user.state = User.State.ACTIVE
        user.save(update_fields=['state'])
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True
        )

        response = self.post_json('/auth/password/request/', {'email': user.email})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(any(
            '/account/password/reset/key/' in str(message.body)
            for message in mail.outbox
        ))

        key = f'{user_pk_to_url_str(user)}-{default_token_generator.make_token(user)}'
        inspected = self.client.get(
            '/auth/password/reset/', HTTP_X_PASSWORD_RESET_KEY=key
        )
        self.assertEqual(inspected.status_code, 400)
        completed = self.post_json('/auth/password/reset/', {
            'key': key, 'password': TEST_PASSWORD,
        })
        self.assertEqual(completed.status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())

    def test_account_mutations_require_csrf(self):
        response = self.client.post(
            '/auth/signup/',
            data=json.dumps({'email': 'new@example.test', 'password': TEST_PASSWORD}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.exists())

    @override_settings(ROOT_URLCONF='config.urls')
    def test_account_routes_are_not_published_yet(self):
        for path in (
            '/auth/signup/', '/auth/login/', '/auth/email/verify/',
            '/auth/email/resend/', '/auth/password/request/',
            '/auth/password/reset/', '/auth/claim/request/', '/auth/claim/complete/',
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
