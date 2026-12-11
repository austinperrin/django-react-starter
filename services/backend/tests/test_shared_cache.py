"""Verify authentication rate-limit cache behavior across processes."""

import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase


@skipUnless(
    settings.CACHES['default']['BACKEND'] == 'django.core.cache.backends.redis.RedisCache',
    'Shared cache integration requires Valkey or Redis.',
)
class SharedCacheTests(SimpleTestCase):
    def test_rate_limit_state_is_visible_to_another_process(self):
        key = f'cache-probe-{uuid4()}'
        try:
            cache.set(key, 'recorded', timeout=60)
            child = subprocess.run(
                [sys.executable, '-c', (
                    'import django; django.setup(); '
                    'from django.core.cache import cache; '
                    'import sys; sys.exit(cache.get(sys.argv[1]) != "recorded")'
                ), key],
                cwd=Path(settings.BASE_DIR),
                env=os.environ.copy(),
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(child.returncode, 0, child.stderr)
        finally:
            cache.delete(key)

    def test_add_is_atomic_across_parallel_clients(self):
        key = f'cache-probe-{uuid4()}'
        try:
            with ThreadPoolExecutor(max_workers=12) as pool:
                results = list(pool.map(
                    lambda _: cache.add(key, 'locked', timeout=60), range(24)
                ))
            self.assertEqual(sum(results), 1)
        finally:
            cache.delete(key)
