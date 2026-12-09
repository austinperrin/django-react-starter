"""Reserve and settle password attempts across backend workers."""

import uuid

from django.db import transaction
from django.utils import timezone

from apps.identity.models import PasswordFailure, User


PASSWORD_FAILURE_CEILING = 100


def reserve_password_attempt(user: User) -> uuid.UUID | None:
    """Reserve one attempt before evaluating a known account's password."""
    with transaction.atomic():
        state, _ = PasswordFailure.objects.select_for_update().get_or_create(user=user)
        if state.disabled_at is not None or state.attempts >= PASSWORD_FAILURE_CEILING:
            return None
        state.attempts += 1
        state.save(update_fields=['attempts'])
        return state.generation


def finish_password_attempt(user_id, generation: uuid.UUID, *, succeeded: bool) -> bool:
    """Keep failures, release a success, and disable at the failure ceiling."""
    with transaction.atomic():
        state = PasswordFailure.objects.select_for_update().get(user_id=user_id)
        if succeeded:
            if state.disabled_at is not None:
                return False
            if state.generation == generation:
                state.attempts -= 1
                state.save(update_fields=['attempts'])
            return True
        if state.generation != generation and state.attempts < PASSWORD_FAILURE_CEILING:
            state.attempts += 1
            state.save(update_fields=['attempts'])
        if state.attempts >= PASSWORD_FAILURE_CEILING:
            state.disabled_at = timezone.now()
            state.save(update_fields=['disabled_at'])
        return False


def reset_password_failures(user_id) -> None:
    """Clear failures only after a completed account sign-in."""
    PasswordFailure.objects.filter(user_id=user_id).update(
        attempts=0, disabled_at=None, generation=uuid.uuid4()
    )
