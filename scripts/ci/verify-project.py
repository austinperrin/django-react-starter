"""Run repository and application checks with isolated backend test state."""

import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]


def isolated_settings(database_name):
  """Generate test settings without connecting to the development cache."""
  return (
    'from copy import deepcopy\n'
    'from config.settings import *\n'
    'DATABASES = deepcopy(DATABASES)\n'
    f'DATABASES["default"]["TEST"] = {{"NAME": {database_name!r}}}\n'
    'CACHES = {"default": {"BACKEND": '
    '"django.core.cache.backends.locmem.LocMemCache"}}\n'
    'MAILERS = {"default": {"BACKEND": '
    '"django.core.mail.backends.locmem.EmailBackend"}}\n'
  )


def run(command, *, cwd=ROOT, env=None):
  print(f'Running {" ".join(str(item) for item in command)}', flush=True)
  subprocess.run(command, cwd=cwd, env=env, check=True)


def main():
  if sys.argv[1:] not in ([], ['--backend-only']):
    print('Usage: python3 scripts/ci/verify-project.py [--backend-only]', file=sys.stderr)
    return 2
  backend_only = sys.argv[1:] == ['--backend-only']
  python = ROOT / '.venv' / 'bin' / 'python'
  if not python.is_file() or not os.access(python, os.X_OK):
    print('Install the backend development dependencies in the root .venv first.', file=sys.stderr)
    return 2
  if not os.environ.get('BACKEND_SECRETS_FILE'):
    print('Set BACKEND_SECRETS_FILE to the development runtime settings file first.', file=sys.stderr)
    return 2

  backend = ROOT / 'services' / 'backend'
  frontend = ROOT / 'services' / 'frontend'
  npm = None
  if not backend_only:
    node = shutil.which('node')
    npm = shutil.which('npm')
    if not node or not npm:
      print('Install Node.js 26 and npm before running project checks.', file=sys.stderr)
      return 2
    version = subprocess.run([node, '--version'], capture_output=True, text=True, check=False)
    if version.returncode or not re.fullmatch(r'v26\.\d+\.\d+\s*', version.stdout):
      print('Project checks require Node.js 26; select it before running this command.', file=sys.stderr)
      return 2
    if not (frontend / 'node_modules' / '.bin' / 'tsc').is_file():
      print('Run npm ci in services/frontend before running project checks.', file=sys.stderr)
      return 2
  try:
    with TemporaryDirectory(prefix='project-check-settings-') as directory:
      settings_path = Path(directory) / 'project_check_settings.py'
      settings_path.write_text(isolated_settings(f'test_local_{secrets.token_hex(12)}'))
      backend_env = dict(os.environ)
      backend_env['DJANGO_SETTINGS_MODULE'] = 'project_check_settings'
      backend_env['BACKEND_DEBUG'] = '1'
      backend_env['PYTHONPATH'] = os.pathsep.join(
        filter(None, (directory, backend_env.get('PYTHONPATH', ''))))
      if not backend_only:
        run(['bash', str(ROOT / 'scripts/ci/test.sh')])
      run([str(python), str(ROOT / 'scripts/ci/check-backend-types.py')])
      run([str(python), 'manage.py', 'test'], cwd=backend, env=backend_env)
      if not backend_only:
        for command in ('test', 'lint', 'typecheck', 'build:assets'):
          run([npm, 'test'] if command == 'test' else [npm, 'run', command], cwd=frontend)
  except subprocess.CalledProcessError as exc:
    return exc.returncode if exc.returncode > 0 else 1
  label = 'Backend' if backend_only else 'Project'
  print(f'{label} checks passed. Shared-cache concurrency remains covered by backend CI.')
  return 0


if __name__ == '__main__':
  raise SystemExit(main())
