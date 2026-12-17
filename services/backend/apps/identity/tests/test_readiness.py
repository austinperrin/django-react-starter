"""Verify missing identity configuration blocks API access safely."""

from unittest.mock import patch

from django.contrib.auth.models import Group
from django.db import OperationalError
from django.test import TestCase

from apps.identity.models import Role


class IdentityReadinessTests(TestCase):
    def test_api_is_unavailable_until_a_default_role_exists(self):
        response = self.client.get('/api/auth/session/')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail'], 'The account service is temporarily unavailable.')
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(self.client.post('/api/auth/signup/', {}).status_code, 503)
        self.assertEqual(self.client.get('/api/health/live/').status_code, 200)

        Role.objects.create(group=Group.objects.create(name='Custom default'), is_default=True)
        self.assertNotEqual(self.client.get('/api/auth/session/').status_code, 503)

    def test_database_errors_do_not_expose_details(self):
        with patch('apps.identity.middleware.readiness.Role.objects.filter', side_effect=OperationalError('private')):
            response = self.client.get('/api/auth/session/')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private', response.content.decode())
