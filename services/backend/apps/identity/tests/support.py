"""Provision identity examples for tests that exercise account behavior."""

from django.test import TestCase, TransactionTestCase

from apps.identity.seeds.roles import seed_roles


class IdentityTestCase(TestCase):
    @classmethod
    def _fixture_setup(cls):
        super()._fixture_setup()  # type: ignore[misc]
        seed_roles()


class IdentityTransactionTestCase(TransactionTestCase):
    @classmethod
    def _fixture_setup(cls):
        super()._fixture_setup()  # type: ignore[misc]
        seed_roles()
