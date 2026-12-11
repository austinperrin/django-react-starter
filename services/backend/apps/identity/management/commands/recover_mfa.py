"""Issue one temporary MFA recovery code after independent identity review."""

import logging
import re
import sys
import uuid

from allauth.mfa.models import Authenticator
from django.core.management.base import BaseCommand, CommandError

from apps.identity.models import User
from apps.identity.services.mfa_policy import FACTOR_TYPES
from apps.identity.services.recovery_codes import issue_operator_recovery_codes


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Issue login and reauthentication codes after independent identity review.'
    requires_migrations_checks = True

    def add_arguments(self, parser):
        parser.add_argument('--user-id', required=True)
        parser.add_argument('--case-id', required=True)

    def handle(self, *args, **options):
        if not sys.stdin.isatty() or not self.stdout.isatty():
            raise CommandError('Run this command in an interactive terminal; do not pipe its output.')
        try:
            user_id = uuid.UUID(options['user_id'])
        except (TypeError, ValueError) as exc:
            raise CommandError('Use a valid account UUID.') from exc

        case_id = options['case_id'].strip()
        if len(case_id) > 120 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', case_id):
            raise CommandError('Use an opaque case ID with letters, digits, dots, dashes, or underscores (120 characters maximum).')

        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise CommandError('Account not found.')
        if not Authenticator.objects.filter(user=user, type__in=FACTOR_TYPES).exists():
            raise CommandError('Account has no enrolled MFA factor.')

        confirmation = input(
            f'Independent identity review recorded in {case_id}. '
            f'Type the account UUID {user_id} to issue two recovery codes: '
        ).strip()
        if confirmation != str(user_id):
            raise CommandError('Account confirmation did not match. No code was issued.')

        login_code, reauthentication_code = issue_operator_recovery_codes(user)
        logger.warning('Operator MFA recovery issued for account %s in case %s', user_id, case_id)
        self.stdout.write('Single-use login code (show once through the verified channel):')
        self.stdout.write(login_code)
        self.stdout.write('Single-use reauthentication code:')
        self.stdout.write(reauthentication_code)
        self.stdout.write('All earlier recovery codes and account sessions were invalidated.')
