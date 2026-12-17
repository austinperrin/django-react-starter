"""Verify operator MFA recovery invalidates old access and limits new codes."""

from io import StringIO
from unittest.mock import patch

from allauth.mfa.models import Authenticator
from django.core.management.base import CommandError
from django.utils import timezone

from apps.identity.management.commands.recover_mfa import Command
from apps.identity.models import RecoveryCode, RecoveryFailure, SecurityEvent, User
from apps.identity.services.recovery_codes import (
    redeem_recovery_code, replace_recovery_codes,
)
from apps.identity.tests.support import IdentityTestCase as TestCase


class OperatorRecoveryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('locked@example.test', 'long-test-password')
        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        self.old_code = replace_recovery_codes(self.user)[0]
        self.old_session_version = self.user.session_version
        RecoveryFailure.objects.create(
            user=self.user, attempts=100, disabled_at=timezone.now(),
        )
        self.output = StringIO()
        self.command = Command(stdout=self.output)

    def run_interactive(self, confirmation):
        with patch('apps.identity.management.commands.recover_mfa.sys.stdin.isatty', return_value=True), patch.object(
            self.command.stdout, 'isatty', return_value=True,
        ), patch('builtins.input', return_value=confirmation):
            self.command.handle(user_id=str(self.user.pk), case_id='CASE-42')

    def test_requires_private_interactive_terminal(self):
        with patch('apps.identity.management.commands.recover_mfa.sys.stdin.isatty', return_value=False):
            with self.assertRaisesRegex(CommandError, 'interactive terminal'):
                self.command.handle(user_id=str(self.user.pk), case_id='CASE-42')
        self.assertTrue(redeem_recovery_code(self.user, self.old_code))

    def test_mismatched_confirmation_does_not_change_account(self):
        with self.assertRaisesRegex(CommandError, 'did not match'):
            self.run_interactive('different-account')
        self.assertEqual(RecoveryCode.objects.filter(user=self.user).count(), 10)
        self.user.refresh_from_db()
        self.assertEqual(self.user.session_version, self.old_session_version)

    def test_case_id_cannot_inject_terminal_controls(self):
        with patch('apps.identity.management.commands.recover_mfa.sys.stdin.isatty', return_value=True), patch.object(
            self.command.stdout, 'isatty', return_value=True,
        ), patch('builtins.input') as confirmation:
            with self.assertRaisesRegex(CommandError, 'opaque case ID'):
                self.command.handle(user_id=str(self.user.pk), case_id='CASE\x1b[31m')
        confirmation.assert_not_called()

    def test_account_without_factor_cannot_receive_codes(self):
        Authenticator.objects.filter(user=self.user).delete()
        with patch('apps.identity.management.commands.recover_mfa.sys.stdin.isatty', return_value=True), patch.object(
            self.command.stdout, 'isatty', return_value=True,
        ), patch('builtins.input') as confirmation:
            with self.assertRaisesRegex(CommandError, 'no enrolled MFA factor'):
                self.command.handle(user_id=str(self.user.pk), case_id='CASE-42')
        confirmation.assert_not_called()

    def test_issuance_invalidates_old_access_and_provides_two_one_use_codes(self):
        with self.assertLogs('apps.identity.management.commands.recover_mfa', level='WARNING') as logs:
            self.run_interactive(str(self.user.pk))
        lines = self.output.getvalue().splitlines()
        login_code = lines[1]
        reauthentication_code = lines[3]
        self.assertNotEqual(login_code, reauthentication_code)
        self.assertNotIn(login_code, logs.output[0])
        self.assertNotIn(reauthentication_code, logs.output[0])
        self.assertIn('CASE-42', logs.output[0])
        self.assertFalse(redeem_recovery_code(self.user, self.old_code))
        state = RecoveryFailure.objects.get(user=self.user)
        self.assertEqual(state.attempts, 0)
        self.assertIsNone(state.disabled_at)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.session_version, self.old_session_version)
        self.assertEqual(RecoveryCode.objects.filter(user=self.user).count(), 2)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.OPERATOR_RECOVERY, subject_id=self.user.pk,
        ).exists())
        self.assertTrue(redeem_recovery_code(self.user, login_code))
        self.assertFalse(redeem_recovery_code(self.user, login_code))
        self.assertTrue(redeem_recovery_code(self.user, reauthentication_code))
