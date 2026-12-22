"""Verify local project checks isolate the backend's destructive test state."""

import importlib.util
import os
from pathlib import Path
from subprocess import CompletedProcess
import sys
from tempfile import TemporaryDirectory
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

  def test_backend_only_needs_no_node_and_keeps_test_services_isolated(self):
    with TemporaryDirectory(prefix='backend-only-check-') as directory:
      root = Path(directory)
      python = root / '.venv' / 'bin' / 'python'
      python.parent.mkdir(parents=True)
      python.touch(mode=0o700)
      calls = []

      def capture(command, *, cwd=None, env=None):
        calls.append((command, cwd, env))
        if env:
          self.assertEqual(env['BACKEND_DEBUG'], '1')
          self.assertEqual(env['DJANGO_SETTINGS_MODULE'], 'project_check_settings')
          settings_file = Path(env['PYTHONPATH'].split(os.pathsep)[0]) / 'project_check_settings.py'
          generated = settings_file.read_text()
          self.assertIn('django.core.cache.backends.locmem.LocMemCache', generated)
          self.assertIn('django.core.mail.backends.locmem.EmailBackend', generated)
          self.assertIn('test_local_', generated)

      with patch.object(verify_project, 'ROOT', root), \
           patch.object(verify_project, 'run', side_effect=capture), \
           patch.object(verify_project.shutil, 'which', return_value=None), \
           patch.dict('os.environ', {'BACKEND_SECRETS_FILE': '/private/test.json'}), \
           patch.object(sys, 'argv', ['verify-project.py', '--backend-only']):
        self.assertEqual(verify_project.main(), 0)
      self.assertEqual(len(calls), 2)
      self.assertEqual(calls[1][0][1:], ['manage.py', 'test'])

  def test_combined_mode_runs_repository_backend_and_frontend_checks(self):
    with TemporaryDirectory(prefix='combined-check-') as directory:
      root = Path(directory)
      python = root / '.venv' / 'bin' / 'python'
      python.parent.mkdir(parents=True)
      python.touch(mode=0o700)
      tsc = root / 'services' / 'frontend' / 'node_modules' / '.bin' / 'tsc'
      tsc.parent.mkdir(parents=True)
      tsc.touch()
      calls = []

      def capture(command, *, cwd=None, env=None):
        calls.append((command, cwd, env))

      with patch.object(verify_project, 'ROOT', root), \
           patch.object(verify_project, 'run', side_effect=capture), \
           patch.object(verify_project.shutil, 'which', side_effect=lambda name: f'/bin/{name}'), \
           patch.object(verify_project.subprocess, 'run',
                        return_value=CompletedProcess(['/bin/node', '--version'], 0, 'v26.15.0\n')), \
           patch.dict('os.environ', {'BACKEND_SECRETS_FILE': '/private/test.json'}), \
           patch.object(sys, 'argv', ['verify-project.py']):
        self.assertEqual(verify_project.main(), 0)
      self.assertEqual(len(calls), 7)
      self.assertEqual(calls[0][0][0], 'bash')
      self.assertEqual(calls[2][0][1:], ['manage.py', 'test'])
      self.assertEqual([call[0][1:] for call in calls[3:]],
                       [['test'], ['run', 'lint'], ['run', 'typecheck'], ['run', 'build:assets']])


if __name__ == '__main__':
  unittest.main()
