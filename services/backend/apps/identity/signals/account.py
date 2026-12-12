"""Synchronize verified email and account-state events with the user model."""

from allauth.account.signals import email_confirmed
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from ..models import SecurityEvent, User
from ..services.security_events import record_security_event


@receiver(email_confirmed, dispatch_uid='identity_activate_verified_local_account')
def activate_verified_local_account(sender, request, email_address, **kwargs):
    """Activate a pending bootstrap administrator after email verification."""
    user = email_address.user
    if (
        email_address.verified
        and user.email
        and user.email.casefold() == email_address.email.casefold()
        and user.state == user.State.PENDING_VERIFICATION
        and user.is_superuser
        and user.has_usable_password()
    ):
        user.email_verified_at = timezone.now()
        user.state = user.State.ACTIVE
        user.save(update_fields=['email_verified_at', 'state'])


@receiver(pre_save, sender=User, dispatch_uid='identity_capture_previous_account_state')
def capture_previous_account_state(sender, instance, using, update_fields=None, **kwargs):
    if update_fields is not None and 'state' not in update_fields:
        return
    instance._identity_previous_state = sender.objects.using(using).filter(
        pk=instance.pk,
    ).values_list('state', flat=True).first()


@receiver(post_save, sender=User, dispatch_uid='identity_record_account_state')
def record_account_state(sender, instance, created, using, update_fields=None, **kwargs):
    if getattr(instance, '_identity_record_state_explicitly', False):
        return
    if created:
        kind = SecurityEvent.Kind.ACCOUNT_CREATED
    elif update_fields is not None and 'state' not in update_fields:
        return
    elif getattr(instance, '_identity_previous_state', instance.state) == instance.state:
        return
    else:
        kind = {
            User.State.ACTIVE: SecurityEvent.Kind.ACCOUNT_ACTIVATED,
            User.State.PENDING_VERIFICATION: SecurityEvent.Kind.ACCOUNT_PENDING,
            User.State.SELF_DEACTIVATED: SecurityEvent.Kind.ACCOUNT_DEACTIVATED,
            User.State.SUSPENDED: SecurityEvent.Kind.ACCOUNT_SUSPENDED,
        }[instance.state]
    record_security_event(kind, subject_id=instance.pk, using=using)
