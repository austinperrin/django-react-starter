"""Prevent account requests when required identity configuration is missing."""

from django.db import DatabaseError
from django.http import JsonResponse

from apps.identity.models import Role


class IdentityReadinessMiddleware:
    """Keep the API unavailable until a default role is configured."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith('/api/') and not request.path_info.startswith('/api/health/'):
            try:
                ready = Role.objects.filter(is_default=True).exists()
            except DatabaseError:
                ready = False
            if not ready:
                response = JsonResponse({'detail': 'The account service is temporarily unavailable.'}, status=503)
                response['Cache-Control'] = 'no-store'
                return response
        return self.get_response(request)
