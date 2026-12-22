"""Check that the pinned-tool fixture runner does not accept skipped coverage."""

import importlib
import importlib.util
import io
from pathlib import Path
import unittest


path = Path(__file__).resolve().parents[1] / 'check-tool-integration.py'
spec = importlib.util.spec_from_file_location('tool_integration_runner', path)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
  def test_rejects_skipped_and_empty_suites(self):
    class SkippedFixture(unittest.TestCase):
      @unittest.skip('fixture prerequisite missing')
      def test_fixture(self):
        pass

    for suite in (unittest.TestSuite(), unittest.defaultTestLoader.loadTestsFromTestCase(SkippedFixture)):
      with self.subTest(suite=suite):
        self.assertEqual(runner.run_suite(suite, stream=io.StringIO()), 1)

  def test_accepts_passing_fixture_and_rejects_failure(self):
    def fail():
      raise AssertionError('fixture failed')

    self.assertEqual(runner.run_suite(unittest.TestSuite([unittest.FunctionTestCase(lambda: None)]),
                                      stream=io.StringIO()), 0)
    self.assertEqual(runner.run_suite(unittest.TestSuite([unittest.FunctionTestCase(fail)]),
                                      stream=io.StringIO()), 1)

  def test_runner_selects_every_real_tool_fixture(self):
    expected = set()
    for module_name, class_name in (('test_shellcheck', 'ShellCheckTests'),
                                    ('test_actionlint', 'ActionlintTests'),
                                    ('test_vale', 'ValeTests'),
                                    ('test_gitleaks', 'GitleaksTests')):
      case = getattr(importlib.import_module(module_name), class_name)
      expected.update(f'{module_name}.{class_name}.{name}' for name in dir(case)
                      if name.startswith('test_real_'))
    self.assertEqual(set(runner.TESTS), expected)
    self.assertEqual(len(runner.TESTS), len(expected))


if __name__ == '__main__':
  unittest.main()
