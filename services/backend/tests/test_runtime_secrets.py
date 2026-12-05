"""Verify the backend's private runtime configuration boundary."""

import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
from config.runtime_secrets import load_backend_secrets  # noqa: E402


class RuntimeSecretsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='backend-secrets-test-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'backend.json'
        self.values = {
            'django_secret_key': 'test-only-' * 7,
            'postgres_db': 'test_db',
            'postgres_user': 'test_user',
            'postgres_password': 'disposable-test-value',
        }
        self.path.write_text(json.dumps(self.values))
        self.path.chmod(0o600)

    def test_settings_use_runtime_file_and_postgresql(self):
        with patch.dict(os.environ, {
            'BACKEND_SECRETS_FILE': str(self.path),
            'POSTGRES_HOST': 'db.internal',
            'POSTGRES_PORT': '5433',
        }):
            settings = importlib.import_module('config.settings')
        self.assertEqual(settings.SECRET_KEY, self.values['django_secret_key'])
        self.assertEqual(settings.DATABASES['default']['ENGINE'],
                         'django.db.backends.postgresql')
        self.assertEqual(settings.DATABASES['default']['PASSWORD'],
                         self.values['postgres_password'])
        self.assertEqual(settings.DATABASES['default']['HOST'], 'db.internal')
        self.assertEqual(settings.DATABASES['default']['PORT'], '5433')
        self.assertEqual(settings.DATABASES['default']['OPTIONS']['sslmode'], 'verify-full')
        self.assertFalse(settings.DEBUG)

    def test_missing_file_location_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ImproperlyConfigured, 'BACKEND_SECRETS_FILE'):
                load_backend_secrets()

    def test_insecure_permissions_are_rejected(self):
        if os.name != 'posix':
            self.skipTest('POSIX file modes required')
        self.path.chmod(0o644)
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'owner-only'):
                load_backend_secrets()

    def test_invalid_content_does_not_appear_in_error(self):
        self.path.write_text('{secret-value-should-not-appear')
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaises(ImproperlyConfigured) as caught:
                load_backend_secrets()
        self.assertNotIn('secret-value-should-not-appear', str(caught.exception))

    def test_required_values_must_be_present(self):
        del self.values['postgres_password']
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'postgres_password'):
                load_backend_secrets()


if __name__ == '__main__':
    unittest.main()
