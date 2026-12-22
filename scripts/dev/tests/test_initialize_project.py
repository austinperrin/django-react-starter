"""Exercise one-time project setup in disposable Git repositories."""

from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo


SOURCE = Path(__file__).resolve().parents[3]


class ProjectInitializationTests(unittest.TestCase):
  def setUp(self):
    self.directory = tempfile.TemporaryDirectory(prefix='project-initialization-test-')
    self.addCleanup(self.directory.cleanup)
    self.root = Path(self.directory.name) / 'project'
    self.root.mkdir()
    names = subprocess.check_output(
      ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=SOURCE)
    for raw_name in names.split(b'\0'):
      if not raw_name:
        continue
      name = raw_name.decode('utf-8')
      source = SOURCE / name
      if source.is_file():
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for name in ('scripts/dev/initialize-project.py',
                 'scripts/dev/tests/test_initialize_project.py'):
      target = self.root / name
      target.parent.mkdir(parents=True, exist_ok=True)
      shutil.copy2(SOURCE / name, target)
    self.git('init', '-q', '-b', 'main')
    self.git('config', 'user.name', 'Fixture Maintainer')
    self.git('config', 'user.email', 'fixture@example.test')
    self.git('add', '.')
    self.git('commit', '-qm', 'test: create project fixture')
    self.git('remote', 'add', 'origin', 'https://github.com/example/project.git')

  def git(self, *arguments):
    return subprocess.run(['git', *arguments], cwd=self.root,
                          capture_output=True, text=True, check=True)

  def helper(self, *arguments, check=True):
    return subprocess.run(
      [sys.executable, str(self.root / 'scripts/dev/initialize-project.py'), *arguments],
      cwd=self.root, capture_output=True, text=True, check=check)

  def configure(self, *arguments, check=True):
    return self.helper('configure', '--repository', 'example/project',
                       '--security-email', 'security@example.test',
                       '--conduct-email', 'conduct@example.test',
                       *arguments, check=check)

  def change_roadmap_cell(self, prefix, column, value):
    path = self.root / 'docs/roadmap/README.md'
    rows = []
    matches = 0
    for row in path.read_text().splitlines(keepends=True):
      if row.startswith(prefix):
        cells = [cell.strip() for cell in row.strip().strip('|').split('|')]
        cells[column] = value
        row = '| ' + ' | '.join(cells) + ' |\n'
        matches += 1
      rows.append(row)
    self.assertEqual(matches, 1)
    path.write_text(''.join(rows))
    self.git('add', 'docs/roadmap/README.md')
    self.git('commit', '-qm', 'test: change baseline status')

  def prepare_finish(self):
    self.configure('--apply')
    (self.root / 'README.md').write_text('# Example Project\n\nProject overview.\n')
    (self.root / '.github/CODEOWNERS').write_text(
      '# Project owners\n* @example\n/.github/CODEOWNERS @example\n')

  def test_preview_does_not_modify_source_files(self):
    result = self.configure()
    self.assertIn('Would update: .github/ISSUE_TEMPLATE/config.yml', result.stdout)
    self.assertEqual(self.git('status', '--porcelain').stdout, '')

  def test_apply_replaces_values_and_finish_removes_only_source_files(self):
    self.prepare_finish()
    self.assertIn('https://github.com/example/project/security/policy',
                  (self.root / '.github/ISSUE_TEMPLATE/config.yml').read_text())
    self.assertIn('../blob/HEAD/SECURITY.md',
                  (self.root / '.github/ISSUE_TEMPLATE/bug_report.yml').read_text())
    self.assertIn('../blob/HEAD/CONTRIBUTING.md',
                  (self.root / '.github/PULL_REQUEST_TEMPLATE.md').read_text())
    self.assertIn('security@example.test',
                  (self.root / 'SECURITY.md').read_text())
    self.assertIn('conduct@example.test',
                  (self.root / 'CODE_OF_CONDUCT.md').read_text())
    preview = self.helper('finish')
    self.assertIn('Would remove: docs/architecture/starter-verification.md', preview.stdout)
    self.assertIn('Would remove: docs/roadmap/milestone-1-django-react-starter/README.md',
                  preview.stdout)
    self.assertIn('Would create: docs/roadmap/milestone-1-django-react-baseline.md',
                  preview.stdout)
    self.assertIn('Milestones 0 and 1 actual start and end:', preview.stdout)
    self.assertFalse((self.root / 'docs/roadmap/milestone-1-django-react-baseline.md').exists())
    self.assertTrue((self.root / 'docs/architecture/starter-verification.md').exists())
    date_before = datetime.now(ZoneInfo('America/Chicago')).date().isoformat()
    self.helper('finish', '--apply')
    date_after = datetime.now(ZoneInfo('America/Chicago')).date().isoformat()
    for name in ('docs/architecture/starter-verification.md',
                 'docs/roadmap/milestone-1-django-react-starter/README.md',
                 'docs/roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md',
                 'docs/roadmap/milestone-1-django-react-starter/phase-7-adoption.md',
                 'docs/runbooks/initialize-repository.md',
                 'scripts/dev/initialize-project.py',
                 'scripts/dev/tests/test_initialize_project.py'):
      self.assertFalse((self.root / name).exists())
    self.assertTrue((self.root / 'docs/adr/template.md').exists())
    self.assertTrue((self.root / 'docs/runbooks/template.md').exists())
    milestone_0 = (self.root / 'docs/roadmap/milestone-0-repository-scaffolding.md').read_text()
    milestone_1 = (self.root / 'docs/roadmap/milestone-1-django-react-baseline.md').read_text()
    self.assertIn('This milestone records the completed repository baseline', milestone_0)
    self.assertIn('milestone-1-django-react-baseline.md', milestone_0)
    self.assertNotIn('milestone-1-django-react-starter/', milestone_0)
    self.assertIn('This milestone records the completed application baseline', milestone_1)
    self.assertIn('sign-in, role and attribute access', milestone_1)
    self.assertIn('Plan the next project goal as Milestone 2', milestone_1)
    self.assertIn('<span style="color: green;">Completed</span>', milestone_1)
    roadmap = (self.root / 'docs/roadmap/README.md').read_text()
    for number, title, estimate in ((0, 'Repository Scaffolding', '5–9 weeks'),
                                    (1, 'Django and React Baseline', '10–15 weeks')):
      milestone_row = next(row for row in roadmap.splitlines()
                           if row.startswith(f'| [Milestone {number}: {title}]'))
      cells = [cell.strip() for cell in milestone_row.strip('|').split('|')]
      self.assertEqual(cells[3], estimate)
      self.assertEqual(cells[4:6], ['Not recorded', 'Not recorded'])
      self.assertIn(cells[6], (date_before, date_after))
      self.assertEqual(cells[7], cells[6])
      self.assertEqual(cells[8], 'Not measured')
    self.assertNotIn('|  | [Phase 0:', roadmap)
    self.assertNotIn('milestone-1-django-react-starter/', roadmap)
    for name in (
      'docs/adr/0007-high-assurance-account-security.md',
      'docs/adr/0008-account-authentication-implementation.md',
      'docs/architecture/identity-security-events.md',
      'docs/runbooks/configure-authentication-cache.md',
      'docs/runbooks/configure-mfa-keys.md',
      'docs/runbooks/configure-trusted-proxies.md',
      'docs/runbooks/recover-mfa-access.md',
    ):
      content = (self.root / name).read_text()
      self.assertIn('[Milestone 1 baseline](../roadmap/milestone-1-django-react-baseline.md)',
                    content)
      self.assertNotIn('phase-4-identity-authorization.md', content)
    self.assertNotIn('austinperrin/scaffolding', milestone_0 + milestone_1)
    self.assertNotIn('austinperrin/base', milestone_0 + milestone_1)
    self.assertNotIn('starter-verification.md', milestone_0 + milestone_1)
    self.assertNotIn('copied workflow', (milestone_0 + milestone_1).lower())
    application_decision = (self.root / 'docs/adr/0005-django-react-application-baseline.md').read_text()
    self.assertNotIn('shared baseline', application_decision.lower())
    self.assertNotIn('installed or tested yet', application_decision.lower())
    for name in (
      'docs/adr/0002-secret-management.md',
      'docs/adr/0006-identity-and-authorization.md',
      'services/backend/README.md',
    ):
      content = (self.root / name).read_text().lower()
      self.assertNotIn('the starter', content, name)
      self.assertNotIn('an adopter', content, name)
    for name in ('docs/adr/0005-django-react-application-baseline.md',
                 'docs/adr/0007-high-assurance-account-security.md',
                 'docs/adr/0008-account-authentication-implementation.md',
                 'docs/runbooks/configure-mfa-keys.md'):
      content = (self.root / name).read_text()
      self.assertNotRegex(content, r'\bPhase [3-7]\b', name)
    self.assertNotIn('PRs #', milestone_0 + milestone_1)
    self.assertNotIn('foundation', (self.root / 'docs/runbooks/configure-github.md').read_text())
    for name in ('docs/adr/0002-secret-management.md',
                 'docs/adr/0006-identity-and-authorization.md'):
      content = (self.root / name).read_text().lower()
      self.assertNotIn('the starter', content, name)
      self.assertNotIn('an adopter', content, name)
    for path in self.root.rglob('*.md'):
      if '.git' not in path.parts:
        content = path.read_text()
        self.assertNotIn('austinperrin/scaffolding', content, str(path))
        self.assertNotIn('austinperrin/base', content, str(path))
        self.assertNotIn('the foundation', content.lower(), str(path))
        self.assertNotIn('milestone-1-django-react-starter/', content, str(path))
        self.assertNotRegex(content.lower(), r'\b(?:the starter|an adopter|adopting project)\b', str(path))

  def test_starter_readme_title_blocks_finish(self):
    self.prepare_finish()
    (self.root / 'README.md').write_text('# Django and React Starter\n\nProject overview.\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('Replace the root README', result.stderr)
    self.assertTrue((self.root / 'scripts/dev/initialize-project.py').exists())

  def test_modified_removal_candidate_blocks_finish(self):
    self.prepare_finish()
    record = self.root / 'docs/architecture/starter-verification.md'
    record.write_text(record.read_text() + '\nProject note.\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('modified', result.stderr)
    self.assertTrue(record.exists())

  def test_incomplete_milestone_blocks_finish(self):
    self.change_roadmap_cell('| [Milestone 1: Django and React starter]', 9,
                             '<span style="color: #ca8a04;">In Progress</span>')
    self.prepare_finish()
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('starter\'s Milestone 1 and each phase', result.stderr)
    self.assertTrue((self.root / 'docs/roadmap/milestone-1-django-react-starter/README.md').exists())

  def test_completed_status_without_actual_end_dates_blocks_finish(self):
    self.change_roadmap_cell('| [Milestone 1: Django and React starter]', 7, 'TBD')
    self.prepare_finish()
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('actual end dates', result.stderr)
    self.assertTrue((self.root / 'docs/roadmap/milestone-1-django-react-starter/README.md').exists())

  def test_incomplete_phase_blocks_finish(self):
    self.change_roadmap_cell('|  | [Phase 7:', 9,
                             '<span style="color: #ca8a04;">In Progress</span>')
    self.prepare_finish()
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('starter\'s Milestone 1 and each phase', result.stderr)
    self.assertTrue((self.root / 'docs/roadmap/milestone-1-django-react-starter/README.md').exists())

  def test_completed_phase_without_actual_end_date_blocks_finish(self):
    self.change_roadmap_cell('|  | [Phase 7:', 7, 'TBD')
    self.prepare_finish()
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('actual end dates', result.stderr)
    self.assertTrue((self.root / 'docs/roadmap/milestone-1-django-react-starter/README.md').exists())

  def test_modified_milestone_blocks_replacement(self):
    self.prepare_finish()
    milestone = self.root / 'docs/roadmap/milestone-0-repository-scaffolding.md'
    milestone.write_text(milestone.read_text() + '\nProject note.\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('modified', result.stderr)
    self.assertTrue((self.root / 'scripts/dev/initialize-project.py').exists())

  def test_existing_project_milestone_blocks_finish(self):
    self.prepare_finish()
    milestone = self.root / 'docs/roadmap/milestone-1-django-react-baseline.md'
    milestone.write_text('# Project milestone\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('Project milestone already exists', result.stderr)
    self.assertEqual(milestone.read_text(), '# Project milestone\n')

  def test_source_remote_blocks_changes(self):
    for repository in ('austinperrin/base', 'austinperrin/scaffolding',
                       'austinperrin/django-react-starter'):
      with self.subTest(repository=repository):
        self.git('remote', 'set-url', 'origin', f'https://github.com/{repository}.git')
        result = self.configure('--apply', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('source repository', result.stderr)
        self.assertEqual(self.git('status', '--porcelain').stdout, '')

  def test_retaining_source_contact_requires_explicit_flag(self):
    result = self.helper('configure', '--repository', 'example/project',
                         '--security-email', 'perrinaustin@gmail.com',
                         '--conduct-email', 'conduct@example.test',
                         '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('Use --retain-source-contact', result.stderr)
    self.assertEqual(self.git('status', '--porcelain').stdout, '')

  def test_any_owner_can_explicitly_keep_monitored_contacts(self):
    result = self.helper('configure', '--repository', 'example/project',
                         '--security-email', 'perrinaustin@gmail.com',
                         '--conduct-email', 'perrinaustin@gmail.com',
                         '--retain-source-contact', '--apply')
    self.assertIn('Setup changes applied', result.stdout)
    (self.root / 'README.md').write_text('# New Project\n\nProject overview.\n')
    (self.root / '.github/CODEOWNERS').write_text(
      '# Project owners\n* @example\n/.github/CODEOWNERS @example\n')
    refused = self.helper('finish', check=False)
    self.assertNotEqual(refused.returncode, 0)
    self.assertIn('Use --retain-source-contact', refused.stderr)
    preview = self.helper('finish', '--retain-source-contact')
    self.assertIn('Would remove: docs/runbooks/initialize-repository.md', preview.stdout)
    self.helper('finish', '--retain-source-contact', '--apply')
    self.assertIn('perrinaustin@gmail.com', (self.root / 'SECURITY.md').read_text())

  def test_same_owner_can_explicitly_keep_monitored_contact(self):
    self.git('remote', 'set-url', 'origin', 'https://github.com/austinperrin/new-project.git')
    preview = self.helper('configure', '--repository', 'austinperrin/new-project',
                          '--security-email', 'perrinaustin@gmail.com',
                          '--conduct-email', 'conduct@example.test',
                          '--retain-source-contact')
    self.assertNotIn('Would update: SECURITY.md', preview.stdout)
    result = self.helper('configure', '--repository', 'austinperrin/new-project',
                         '--security-email', 'perrinaustin@gmail.com',
                         '--conduct-email', 'conduct@example.test',
                         '--retain-source-contact', '--apply')
    self.assertIn('Setup changes applied', result.stdout)

  def test_unneeded_retain_contact_flag_is_rejected(self):
    result = self.configure('--retain-source-contact', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('requires a matching reporting address', result.stderr)
    self.assertEqual(self.git('status', '--porcelain').stdout, '')

  def test_example_owners_block_finish(self):
    self.configure('--apply')
    (self.root / 'README.md').write_text('# Example Project\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('CODEOWNERS', result.stderr)
    self.assertTrue((self.root / 'docs/architecture/starter-verification.md').exists())

  def test_wrong_destination_link_blocks_finish(self):
    self.prepare_finish()
    chooser = self.root / '.github/ISSUE_TEMPLATE/config.yml'
    chooser.write_text(chooser.read_text().replace('example/project', 'example/other'))
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('Confirm the new repository links', result.stderr)
    self.assertTrue((self.root / 'docs/architecture/starter-verification.md').exists())

  def test_failed_link_check_restores_all_cleanup_candidates(self):
    self.prepare_finish()
    (self.root / 'README.md').write_text('# Example Project\n\n[Missing](missing.md)\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('check-links.sh failed', result.stderr)
    self.assertTrue((self.root / 'docs/architecture/starter-verification.md').exists())
    self.assertTrue((self.root / 'docs/roadmap/milestone-1-django-react-starter/README.md').exists())
    self.assertFalse((self.root / 'docs/roadmap/milestone-1-django-react-baseline.md').exists())
    self.assertTrue((self.root / 'scripts/dev/initialize-project.py').exists())
    self.assertIn('initialize-repository.md',
                  (self.root / 'docs/runbooks/README.md').read_text())

  def test_unexpected_incoming_link_blocks_finish(self):
    self.prepare_finish()
    extra = self.root / 'docs' / 'project-note.md'
    extra.write_text('# Project Note\n\n[Setup](runbooks/initialize-repository.md)\n')
    result = self.helper('finish', '--apply', check=False)
    self.assertNotEqual(result.returncode, 0)
    self.assertIn('incoming initialization-runbook link', result.stderr)
    self.assertTrue((self.root / 'docs/runbooks/initialize-repository.md').exists())


if __name__ == '__main__':
  unittest.main()
