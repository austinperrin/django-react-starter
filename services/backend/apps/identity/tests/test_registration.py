"""Check email-first registration and its security boundaries."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import re
from io import BytesIO
from threading import Barrier
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from django.core import mail
from django.core.cache import caches
from django.db import close_old_connections
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import RegistrationRequest, User
from apps.identity.tests.support import IdentityTestCase as TestCase, IdentityTransactionTestCase as TransactionTestCase


@override_settings(
    ROOT_URLCONF='apps.identity.api.urls',
    DEBUG=True,
    FRONTEND_ORIGIN='http://127.0.0.1:5173',
    HEADLESS_FRONTEND_URLS={
        'account_reset_password': 'http://127.0.0.1:5173/account/password/reset',
        'account_reset_password_from_key': 'http://127.0.0.1:5173/account/password/reset/key/{key}',
        'account_signup': 'http://127.0.0.1:5173/account/signup',
    },
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
)
class RegistrationTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        lookup = patch('apps.identity.password_policy.urlopen', side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'))
        lookup.start()
        self.addCleanup(lookup.stop)
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post(self, path, data):
        return self.client.post(path, data=json.dumps(data), content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf)

    def request_link(self, email):
        response = self.post('/auth/signup/', {'email': email})
        self.assertEqual(response.status_code, 200, response.content)
        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert link
        return unquote(urlsplit(link.group()).path.rsplit('/', 1)[-1])

    def test_cross_browser_completion_is_single_use_and_never_signs_in(self):
        token = self.request_link('New.User@example.test')
        self.assertFalse(User.objects.exists())
        self.assertNotIn(token, RegistrationRequest.objects.get().token_hash)
        other = Client(enforce_csrf_checks=True)
        csrf = other.get('/auth/csrf/').json()['csrfToken']
        payload = {'token': token, 'password': 'Good-Long-Example-Passphrase-482!'}
        # A GET cannot consume the link or create an account.
        self.assertNotEqual(self.client.get('/auth/signup/complete/').status_code, 200)
        self.assertFalse(User.objects.exists())
        completed = other.post('/auth/signup/complete/', data=json.dumps(payload), content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(completed.status_code, 200, completed.content)
        user = User.objects.get()
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertTrue(user.check_password(payload['password']))
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(other.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post('/auth/signup/complete/', payload).status_code, 400)

    def test_existing_account_response_is_generic_and_password_unchanged(self):
        user = User.objects.create_user('owner@example.test', 'Original-Password-123!')
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        unknown = self.post('/auth/signup/', {'email': 'new@example.test'})
        existing = self.post('/auth/signup/', {'email': 'OWNER@example.test'})
        self.assertEqual(unknown.status_code, existing.status_code)
        self.assertEqual(unknown.content, existing.content)
        self.assertIn('already exists', str(mail.outbox[-1].body))
        user.refresh_from_db()
        self.assertTrue(user.check_password('Original-Password-123!'))

    def test_expired_and_superseded_by_existing_account_cannot_complete(self):
        token = self.request_link('new@example.test')
        ticket = RegistrationRequest.objects.get()
        RegistrationRequest.objects.filter(pk=ticket.pk).update(created_at=timezone.now() - timedelta(hours=2))
        data = {'token': token, 'password': 'Good-Long-Example-Passphrase-482!'}
        self.assertEqual(self.post('/auth/signup/complete/', data).status_code, 400)
        self.assertFalse(User.objects.exists())
        RegistrationRequest.objects.filter(pk=ticket.pk).update(created_at=timezone.now())
        User.objects.create_user('new@example.test', 'Original-Password-123!')
        self.assertEqual(self.post('/auth/signup/complete/', data).status_code, 400)

    def test_request_requires_csrf_and_rejects_old_signup_payload(self):
        response = self.client.post('/auth/signup/', data=json.dumps({'email': 'new@example.test'}), content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.exists())

    def test_password_reset_sends_only_for_existing_account_and_uses_frontend_origin(self):
        from allauth.account.models import EmailAddress

        user = User.objects.create_user('owner@example.test', 'Original-Password-123!')
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        unknown = self.post('/auth/password/request/', {'email': 'unknown@example.test'})
        self.assertEqual(len(mail.outbox), 0)
        known = self.post('/auth/password/request/', {'email': user.email})
        self.assertEqual(unknown.status_code, known.status_code)
        self.assertEqual(unknown.content, known.content)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('http://127.0.0.1:5173/account/password/reset/key/', str(mail.outbox[0].body))

    def test_unverified_account_cannot_request_or_use_reset_token(self):
        from allauth.account.utils import user_pk_to_url_str
        from django.contrib.auth.tokens import default_token_generator

        user = User.objects.create_user('pending@example.test', 'Original-Password-123!')
        response = self.post('/auth/password/request/', {'email': user.email})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        key = f'{user_pk_to_url_str(user)}-{default_token_generator.make_token(user)}'
        inspected = self.client.get('/auth/password/reset/', HTTP_X_PASSWORD_RESET_KEY=key)
        self.assertEqual(inspected.status_code, 400)
        result = self.post('/auth/password/reset/', {'key': key, 'password': 'Good-Long-Example-Passphrase-482!'})
        self.assertEqual(result.status_code, 400)
        user.refresh_from_db()
        self.assertTrue(user.check_password('Original-Password-123!'))

    def test_new_request_cleans_expired_requests(self):
        self.request_link('old@example.test')
        RegistrationRequest.objects.update(created_at=timezone.now() - timedelta(hours=2))
        self.request_link('new@example.test')
        self.assertFalse(RegistrationRequest.objects.filter(email='old@example.test').exists())
        self.assertTrue(RegistrationRequest.objects.filter(email='new@example.test').exists())

    def test_multiple_links_only_allow_first_completion(self):
        first = self.request_link('new@example.test')
        second = self.request_link('NEW@example.test')
        password = 'Good-Long-Example-Passphrase-482!'
        self.assertEqual(self.post('/auth/signup/complete/', {'token': first, 'password': password}).status_code, 200)
        self.assertEqual(self.post('/auth/signup/complete/', {'token': second, 'password': password}).status_code, 400)
        self.assertEqual(User.objects.count(), 1)

    def test_old_password_signup_payload_cannot_create_account(self):
        response = self.post('/auth/signup/', {'email': 'new@example.test', 'password': 'Attacker-Password-123!'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())
        self.assertFalse(RegistrationRequest.objects.exists())


@override_settings(
    ROOT_URLCONF='apps.identity.api.urls',
    DEBUG=True,
    FRONTEND_ORIGIN='http://127.0.0.1:5173',
    HEADLESS_FRONTEND_URLS={
        'account_reset_password': 'http://127.0.0.1:5173/account/password/reset',
        'account_reset_password_from_key': 'http://127.0.0.1:5173/account/password/reset/key/{key}',
        'account_signup': 'http://127.0.0.1:5173/account/signup',
    },
    MAILERS={'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}},
)
class ConcurrentRegistrationTests(TransactionTestCase):
    def test_same_link_can_only_complete_once_concurrently(self):
        from django.contrib.auth.models import Group
        from apps.identity.models import Role

        if not Role.objects.filter(is_default=True).exists():
            group, _ = Group.objects.get_or_create(name='Registration test default')
            Role.objects.create(group=group, is_default=True)
        caches['default'].clear()
        client = Client(enforce_csrf_checks=True)
        csrf = client.get('/auth/csrf/').json()['csrfToken']
        requested = client.post('/auth/signup/', data=json.dumps({'email': 'race@example.test'}), content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(requested.status_code, 200)
        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert link is not None
        token = unquote(urlsplit(link.group()).path.rsplit('/', 1)[-1])
        barrier = Barrier(2)

        def complete():
            close_old_connections()
            try:
                local = Client(enforce_csrf_checks=True)
                local_csrf = local.get('/auth/csrf/').json()['csrfToken']
                barrier.wait(timeout=10)
                response = local.post('/auth/signup/complete/', data=json.dumps({'token': token, 'password': 'Good-Long-Example-Passphrase-482!'}), content_type='application/json', HTTP_X_CSRFTOKEN=local_csrf)
                return response.status_code
            finally:
                close_old_connections()

        with patch('apps.identity.password_policy.urlopen', side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n')):
            with ThreadPoolExecutor(max_workers=2) as pool:
                statuses = list(pool.map(lambda _: complete(), range(2)))
        self.assertEqual(sorted(statuses), [200, 400])
        self.assertEqual(User.objects.filter(email__iexact='race@example.test').count(), 1)
