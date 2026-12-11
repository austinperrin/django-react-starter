"""Enforce idle and overall limits on authenticated browser sessions."""

from django.contrib.auth import SESSION_KEY, logout
from django.utils import timezone


SESSION_STARTED_KEY = 'identity_session_started_at'
SESSION_LAST_ACTIVITY_KEY = 'identity_session_last_activity_at'
IDLE_SECONDS = 15 * 60
OVERALL_SECONDS = 8 * 60 * 60


class SessionLimitMiddleware:
    """Discard expired or ineligible sessions before protected views run."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if not user.is_authenticated:
            if SESSION_KEY in request.session:
                request.session.flush()
            return self.get_response(request)

        now = timezone.now().timestamp()
        started = request.session.get(SESSION_STARTED_KEY)
        last_activity = request.session.get(SESSION_LAST_ACTIVITY_KEY)
        if (
            not isinstance(started, (int, float))
            or not isinstance(last_activity, (int, float))
            or now < last_activity
            or now < started
            or now - last_activity >= IDLE_SECONDS
            or now - started >= OVERALL_SECONDS
        ):
            logout(request)
            return self.get_response(request)

        request.session[SESSION_LAST_ACTIVITY_KEY] = now
        return self.get_response(request)
