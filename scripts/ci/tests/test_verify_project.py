"""Verify local project checks isolate the backend's destructive test state."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('verify_project', ROOT / 'scripts/ci/verify-project.py')
assert SPEC is not None and SPEC.loader is not None
verify_project = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify_project)


class LocalTestIsolationTests(unittest.TestCase):
  def test_test_settings_use_a_separate_database_and_never_the_runtime_cache(self):
    config = ModuleType('config')
    settings = ModuleType('config.settings')
    settings.DATABASES = {'default': {'NAME': 'development', 'HOST': 'db.example.test'}}
    settings.CACHES = {'default': {'BACKEND': 'remote-cache', 'LOCATION': 'development'}}
    settings.MAILERS = {'default': {'BACKEND': 'production-mail'}}
    namespace = {}
    with patch.dict(sys.modules, {'config': config, 'config.settings': settings}):
      exec(verify_project.isolated_settings('test_local_example'), namespace)
    self.assertEqual(namespace['DATABASES']['default']['NAME'], 'development')
    self.assertEqual(namespace['DATABASES']['default']['TEST']['NAME'], 'test_local_example')
    self.assertNotIn('TEST', settings.DATABASES['default'])
    self.assertEqual(namespace['CACHES']['default']['BACKEND'],
                     'django.core.cache.backends.locmem.LocMemCache')
    self.assertNotIn('LOCATION', namespace['CACHES']['default'])
    self.assertEqual(settings.CACHES['default']['BACKEND'], 'remote-cache')
    self.assertEqual(namespace['MAILERS']['default']['BACKEND'],
                     'django.core.mail.backends.locmem.EmailBackend')
    self.assertEqual(settings.MAILERS['default']['BACKEND'], 'production-mail')


if __name__ == '__main__':
  unittest.main()
