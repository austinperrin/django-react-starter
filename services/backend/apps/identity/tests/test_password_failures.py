"""Verify persistent password limits through the selected account route."""

import json
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from allauth.account.models import EmailAddress
from django.core.cache import caches
from django.db import close_old_connections, connection
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import PasswordFailure, User
from apps.identity.services.password_failures import (
    PASSWORD_FAILURE_CEILING,
    finish_password_attempt,
    reserve_password_attempt,
    reset_password_failures,
)
from apps.identity.tests.support import IdentityTestCase as TestCase, IdentityTransactionTestCase as TransactionTestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


@override_settings(ROOT_URLCONF='apps.identity.api.urls')
class PasswordFailureRouteTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, primary=True, verified=True
        )
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def login(self, password):
        return self.client.post(
            '/auth/login/',
            data=json.dumps({'email': self.user.email, 'password': password}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_failed_attempt_disables_password_at_ceiling(self):
        state = PasswordFailure.objects.create(
            user=self.user, attempts=PASSWORD_FAILURE_CEILING - 1
        )
        self.assertEqual(self.login('wrong password').status_code, 400)
        state.refresh_from_db()
        self.assertEqual(state.attempts, PASSWORD_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)
        caches['default'].clear()  # A new rate-limit window cannot reenable the password.
        blocked = self.login(TEST_PASSWORD)
        self.assertEqual(blocked.status_code, 400)
        unknown = self.client.post(
            '/auth/login/',
            data=json.dumps({'email': 'unknown@example.test', 'password': TEST_PASSWORD}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )
        self.assertEqual(blocked.content, unknown.content)
        state.refresh_from_db()
        self.assertEqual(state.attempts, PASSWORD_FAILURE_CEILING)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        reset_password_failures(self.user.pk)  # Simulate a future verified rebinding.
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.login(TEST_PASSWORD).status_code, 200)
        state.refresh_from_db()
        self.assertEqual(state.attempts, 0)
        self.assertIsNone(state.disabled_at)

    def test_failure_finishing_after_successful_reset_starts_new_count(self):
        state = PasswordFailure.objects.create(user=self.user, attempts=17)
        generation = reserve_password_attempt(self.user)
        assert generation is not None
        reset_password_failures(self.user.pk)
        finish_password_attempt(self.user.pk, generation, succeeded=False)
        state.refresh_from_db()
        self.assertEqual(state.attempts, 1)
        self.assertIsNone(state.disabled_at)

    def test_success_releases_reservation_and_completed_login_resets(self):
        state = PasswordFailure.objects.create(user=self.user, attempts=17)
        self.assertEqual(self.login(TEST_PASSWORD).status_code, 200)
        state.refresh_from_db()
        self.assertEqual(state.attempts, 0)
        self.assertIsNone(state.disabled_at)


@skipUnless(connection.vendor == 'postgresql', 'Concurrency requires PostgreSQL row locks.')
class PasswordFailureConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_concurrent_reservations_never_exceed_ceiling(self):
        user = User.objects.create_user('parallel@example.test', TEST_PASSWORD)
        PasswordFailure.objects.create(user=user)

        def attempt(_):
            close_old_connections()
            try:
                generation = reserve_password_attempt(user)
                if generation is not None:
                    finish_password_attempt(user.pk, generation, succeeded=False)
                return generation is not None
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(120)))
        state = PasswordFailure.objects.get(user=user)
        self.assertEqual(sum(results), PASSWORD_FAILURE_CEILING)
        self.assertEqual(state.attempts, PASSWORD_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)
