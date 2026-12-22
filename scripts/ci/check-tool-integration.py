"""Run the pinned-tool integration fixtures and reject missing prerequisites."""

from pathlib import Path
import sys
import unittest


TESTS = (
  'test_shellcheck.ShellCheckTests.test_real_shellcheck_accepts_valid_script_and_rejects_unquoted_expansion',
  'test_actionlint.ActionlintTests.test_real_tool_accepts_workflow_and_rejects_invalid_expression',
  'test_vale.ValeTests.test_real_rules_reject_exclamations_and_ignore_fenced_examples',
  'test_gitleaks.GitleaksTests.test_real_scanner_detects_staged_synthetic_value_and_redacts_it',
  'test_gitleaks.GitleaksTests.test_real_scanner_detects_removed_value_in_history',
)


def run_suite(suite, *, stream=None):
  """Fail when a selected fixture fails, is skipped, or is absent."""
  result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
  if not result.testsRun:
    print('Error: no pinned-tool integration fixtures ran.', file=stream or sys.stderr)
    return 1
  if result.skipped:
    print('Error: pinned-tool integration fixtures must not be skipped.', file=stream or sys.stderr)
    return 1
  if not result.wasSuccessful():
    return 1
  return 0


def main():
  if len(sys.argv) != 1:
    print('Usage: python3 scripts/ci/check-tool-integration.py', file=sys.stderr)
    return 2
  sys.path.insert(0, str(Path(__file__).resolve().parent / 'tests'))
  suite = unittest.defaultTestLoader.loadTestsFromNames(TESTS)
  return run_suite(suite)


if __name__ == '__main__':
  raise SystemExit(main())
