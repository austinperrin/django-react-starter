"""Check first-administrator bootstrap without accessing a database."""

from contextlib import ExitStack, nullcontext
from io import BytesIO, StringIO
from unittest.mock import patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from apps.identity.management.commands.bootstrap_admin import Command, Role, User


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


class BootstrapAdminTests(SimpleTestCase):
    def setUp(self):
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        breach_lookup.start()
        self.addCleanup(breach_lookup.stop)

    @override_settings(DEBUG=False)
    def test_verification_bypass_requires_debug_mode(self):
        with patch('builtins.input') as email_prompt:
            with self.assertRaisesRegex(CommandError, 'requires backend debug mode'):
                Command().handle(skip_email_verification=True)

        email_prompt.assert_not_called()

    def test_invalid_email_stops_before_password_prompt(self):
        with patch('builtins.input', return_value='invalid-email'):
            with patch('getpass.getpass') as password_prompt:
                with self.assertRaisesRegex(CommandError, 'valid administrator email'):
                    Command().handle()

        password_prompt.assert_not_called()

    def test_password_confirmation_must_match(self):
        with patch('builtins.input', return_value='admin@example.test'):
            with patch('getpass.getpass', side_effect=[TEST_PASSWORD, 'different']):
                with self.assertRaisesRegex(CommandError, 'Passwords do not match'):
                    Command().handle()

    def test_weak_password_stops_before_database_access(self):
        with patch('builtins.input', return_value='admin@example.test'):
            with patch('getpass.getpass', side_effect=['password'] * 2):
                with patch('apps.identity.management.commands.bootstrap_admin.connection') as db:
                    with self.assertRaisesRegex(CommandError, 'configured requirements'):
                        Command().handle()

        db.cursor.assert_not_called()

    def test_existing_administrator_blocks_second_bootstrap(self):
        with ExitStack() as stack:
            stack.enter_context(patch('builtins.input', return_value='admin@example.test'))
            stack.enter_context(patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2))
            stack.enter_context(patch(
                'apps.identity.management.commands.bootstrap_admin.transaction.atomic',
                return_value=nullcontext(),
            ))
            stack.enter_context(patch('apps.identity.management.commands.bootstrap_admin.connection'))
            users = stack.enter_context(patch.object(User.objects, 'filter'))
            create_user = stack.enter_context(patch.object(User.objects, 'create_superuser'))

            users.return_value.exists.return_value = True
            with self.assertRaisesRegex(CommandError, 'already exists'):
                Command().handle()

        create_user.assert_not_called()

    def test_first_bootstrap_uses_prompted_password_without_printing_it(self):
        output = StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch('builtins.input', return_value='admin@example.test'))
            stack.enter_context(patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2))
            stack.enter_context(patch(
                'apps.identity.management.commands.bootstrap_admin.transaction.atomic',
                return_value=nullcontext(),
            ))
            stack.enter_context(patch('apps.identity.management.commands.bootstrap_admin.connection'))
            users = stack.enter_context(patch.object(User.objects, 'filter'))
            create_user = stack.enter_context(patch.object(User.objects, 'create_superuser'))

            users.return_value.exists.return_value = False
            Command(stdout=output).handle()

        create_user.assert_called_once_with(
            email='admin@example.test', password=TEST_PASSWORD,
        )
        self.assertIn('pending email verification', output.getvalue())
        self.assertNotIn(TEST_PASSWORD, output.getvalue())

    def test_missing_default_role_explains_how_to_provision_it(self):
        with ExitStack() as stack:
            stack.enter_context(patch('builtins.input', return_value='admin@example.test'))
            stack.enter_context(patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2))
            stack.enter_context(patch(
                'apps.identity.management.commands.bootstrap_admin.transaction.atomic',
                return_value=nullcontext(),
            ))
            stack.enter_context(patch('apps.identity.management.commands.bootstrap_admin.connection'))
            users = stack.enter_context(patch.object(User.objects, 'filter'))
            users.return_value.exists.return_value = False
            stack.enter_context(patch.object(User.objects, 'create_superuser', side_effect=Role.DoesNotExist))
            with self.assertRaisesRegex(CommandError, 'default role.*seed_identity'):
                Command().handle()

    @override_settings(DEBUG=True)
    def test_explicit_development_bypass_activates_account_without_marking_email_verified(self):
        output = StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch('builtins.input', return_value='admin@example.test'))
            stack.enter_context(patch('getpass.getpass', side_effect=[TEST_PASSWORD] * 2))
            stack.enter_context(patch(
                'apps.identity.management.commands.bootstrap_admin.transaction.atomic',
                return_value=nullcontext(),
            ))
            stack.enter_context(patch('apps.identity.management.commands.bootstrap_admin.connection'))
            users = stack.enter_context(patch.object(User.objects, 'filter'))
            create_user = stack.enter_context(patch.object(User.objects, 'create_superuser'))

            users.return_value.exists.return_value = False
            Command(stdout=output).handle(skip_email_verification=True)

        administrator = create_user.return_value
        self.assertEqual(administrator.state, User.State.ACTIVE)
        administrator.save.assert_called_once_with(update_fields=['state'])
        self.assertIn('without email verification', output.getvalue())
