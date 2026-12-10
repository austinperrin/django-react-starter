"""Verify the persistent factor failure ceiling across PostgreSQL workers."""

from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from allauth.mfa.models import Authenticator
from django.db import connection, connections
from django.test import TransactionTestCase

from apps.identity.models import FactorFailure, User
from apps.identity.services.factor_failures import (
    FACTOR_FAILURE_CEILING, finish_factor_attempt, reserve_factor_attempt,
)


@skipUnless(connection.vendor == 'postgresql', 'Concurrency requires PostgreSQL row locks.')
class FactorFailureConcurrencyTests(TransactionTestCase):
    serialized_rollback = True  # Preserve migration-seeded roles after flush.

    def test_concurrent_reservations_stop_at_factor_ceiling(self):
        user = User.objects.create_user(
            'factor-parallel@example.test', 'test-password-only-12345',
        )
        factor = Authenticator.objects.create(
            user=user, type=Authenticator.Type.TOTP, data={},
        )
        FactorFailure.objects.create(authenticator=factor)

        def attempt(_):
            try:
                generation = reserve_factor_attempt(factor)
                if generation is not None:
                    finish_factor_attempt(factor.pk, generation, succeeded=False)
                return generation is not None
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(120)))
        state = FactorFailure.objects.get(authenticator=factor)
        self.assertEqual(sum(results), FACTOR_FAILURE_CEILING)
        self.assertEqual(state.attempts, FACTOR_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)
