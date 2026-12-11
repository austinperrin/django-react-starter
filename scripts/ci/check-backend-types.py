"""Type-check the Django backend with isolated, disposable settings values."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main() -> int:
    if len(sys.argv) != 1:
        print('Usage: python3 scripts/ci/check-backend-types.py', file=sys.stderr)
        return 2

    repository_root = Path(__file__).resolve().parents[2]
    backend_root = repository_root / 'services' / 'backend'
    backend_python = repository_root / '.venv' / 'bin' / 'python'

    if not backend_python.is_file():
        print('Backend .venv is missing. Install backend dependencies first.', file=sys.stderr)
        return 2

    with TemporaryDirectory(prefix='backend-types-') as directory:
        secrets_file = Path(directory) / 'secrets.json'
        secrets_file.write_text(json.dumps({
            'django_secret_key': 'test-only-' * 7,
            'postgres_db': 'test_db',
            'postgres_user': 'test_user',
            'postgres_password': 'disposable-test-value',
            'cache_url': 'redis://127.0.0.1:6379/0',
            'mail_host': 'mail.example.test',
            'mail_port': 587,
            'mail_security': 'starttls',
            'mail_from_address': 'accounts@example.test',
        }))
        secrets_file.chmod(0o600)

        environment = dict(os.environ)
        environment['BACKEND_SECRETS_FILE'] = str(secrets_file)
        environment['MYPY_CACHE_DIR'] = directory
        environment['PYTHONDONTWRITEBYTECODE'] = '1'

        result = subprocess.run(
            [str(backend_python), '-m', 'mypy'],
            cwd=backend_root,
            env=environment,
            check=False,
        )
        return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
