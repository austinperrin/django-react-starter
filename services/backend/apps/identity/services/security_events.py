"""Write only allowlisted event names and stable identifiers."""

from apps.identity.models import SecurityEvent


def record_security_event(
    kind: SecurityEvent.Kind, *, subject_id=None, actor_id=None, role_id=None,
    using='default',
):
    """Reject free-form event names and omit request content by construction."""
    if kind not in SecurityEvent.Kind:
        raise ValueError('Unknown identity security event.')
    return SecurityEvent.objects.using(using).create(
        kind=kind, subject_id=subject_id, actor_id=actor_id, role_id=role_id,
    )
