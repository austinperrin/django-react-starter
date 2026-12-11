"""Reserve and settle factor attempts across backend workers."""

import uuid

from allauth.mfa.models import Authenticator
from django.db import transaction
from django.utils import timezone

from apps.identity.models import FactorFailure


FACTOR_FAILURE_CEILING = 100


def reserve_factor_attempt(authenticator: Authenticator) -> uuid.UUID | None:
    """Reserve a single attempt before checking an enrolled factor."""
    with transaction.atomic():
        state, _ = FactorFailure.objects.select_for_update().get_or_create(
            authenticator=authenticator,
        )
        if state.disabled_at is not None or state.attempts >= FACTOR_FAILURE_CEILING:
            return None
        state.attempts += 1
        state.save(update_fields=['attempts'])
        return state.generation


def finish_factor_attempt(authenticator_id: int, generation: uuid.UUID, *, succeeded: bool) -> bool:
    """Count a failure or release a valid reservation without resetting history."""
    with transaction.atomic():
        state = FactorFailure.objects.select_for_update().get(
            authenticator_id=authenticator_id,
        )
        if succeeded:
            if state.disabled_at is not None:
                return False
            if state.generation == generation:
                state.attempts -= 1
                state.save(update_fields=['attempts'])
            return True
        if state.generation != generation and state.attempts < FACTOR_FAILURE_CEILING:
            state.attempts += 1
            state.save(update_fields=['attempts'])
        if state.attempts >= FACTOR_FAILURE_CEILING:
            state.disabled_at = timezone.now()
            state.save(update_fields=['disabled_at'])
        return False


def reset_factor_failures(authenticator_id: int) -> None:
    """Clear old failures only after an MFA step completes successfully."""
    FactorFailure.objects.filter(authenticator_id=authenticator_id).update(
        attempts=0, disabled_at=None, generation=uuid.uuid4(),
    )
