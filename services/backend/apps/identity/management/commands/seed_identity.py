"""Apply the identity domain's example configuration."""

from django.core.management.base import BaseCommand

from apps.identity.seeds.roles import seed_roles


class Command(BaseCommand):
    help = 'Create example identity roles and ensure a default role exists.'

    def handle(self, *args, **options):
        seed_roles()
        self.stdout.write(self.style.SUCCESS('Identity roles are ready.'))
