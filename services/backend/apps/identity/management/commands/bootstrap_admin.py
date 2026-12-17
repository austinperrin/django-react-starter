"""Create the first system administrator without a stored setup password."""

import getpass

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, IntegrityError, transaction

from apps.identity.models import Role, User


# Transaction-scoped PostgreSQL advisory lock for the one-time bootstrap.
BOOTSTRAP_LOCK = (0x4944454E, 0x54495459)


class Command(BaseCommand):
    help = 'Create the first system administrator pending email verification.'
    requires_migrations_checks = True

    def add_arguments(self, parser):
        parser.add_argument(
            '--skip-email-verification',
            action='store_true',
            help='Activate the administrator immediately when backend debug mode is enabled.',
        )

    def handle(self, *args, **options):
        skip_verification = options.get('skip_email_verification', False)
        if skip_verification and not settings.DEBUG:
            raise CommandError('--skip-email-verification requires backend debug mode.')

        email = input('Administrator email: ').strip()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError('Enter a valid administrator email address.') from exc

        password = getpass.getpass('Password: ')
        confirmation = getpass.getpass('Confirm password: ')
        if password != confirmation:
            raise CommandError('Passwords do not match.')

        try:
            validate_password(password, user=User(email=email))
        except ValidationError as exc:
            raise CommandError('Password does not meet the configured requirements.') from exc

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_xact_lock(%s, %s)', BOOTSTRAP_LOCK)

                if User.objects.filter(is_superuser=True).exists():
                    raise CommandError('A system administrator already exists.')

                administrator = User.objects.create_superuser(email=email, password=password)
                if skip_verification:
                    administrator.state = User.State.ACTIVE
                    administrator.save(update_fields=['state'])
        except Role.DoesNotExist as exc:
            raise CommandError(
                'A default role is required. Run seed_identity or configure a default role first.'
            ) from exc
        except IntegrityError as exc:
            raise CommandError('Could not create the administrator account. '
                               'Confirm that the email is not already in use.') from exc

        if skip_verification:
            self.stdout.write(self.style.WARNING(
                'Development administrator activated without email verification.'
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                'System administrator created pending email verification.'
            ))
