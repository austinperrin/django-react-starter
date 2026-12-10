"""Reencrypt stored TOTP seeds with the currently active runtime key."""

from allauth.mfa.models import Authenticator
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

from apps.identity.mfa_adapter import MFAAdapter, configured_mfa_keys


class Command(BaseCommand):
    help = 'Reencrypt TOTP seeds under the active MFA key without printing them.'

    def handle(self, *args, **options):
        try:
            _, active = configured_mfa_keys()
            adapter = MFAAdapter()
            changed = 0
            checked = 0
            last_pk = 0
            while True:
                ids = list(Authenticator.objects.filter(
                    type=Authenticator.Type.TOTP, pk__gt=last_pk,
                ).order_by('pk').values_list('pk', flat=True)[:100])
                if not ids:
                    break
                for pk in ids:
                    with transaction.atomic():
                        authenticator = Authenticator.objects.select_for_update().get(pk=pk)
                        plaintext = adapter.decrypt(authenticator.data['secret'])
                        checked += 1
                        if not authenticator.data['secret'].startswith(f'v1:{active}:'):
                            authenticator.data = {
                                **authenticator.data,
                                'secret': adapter.encrypt(plaintext),
                            }
                            authenticator.save(update_fields=['data'])
                            changed += 1
                last_pk = ids[-1]
        except (ImproperlyConfigured, KeyError) as exc:
            raise CommandError('TOTP rewrapping stopped: an encryption key or seed is unavailable.') from exc
        self.stdout.write(f'Checked {checked} TOTP secrets; rewrapped {changed}.')
