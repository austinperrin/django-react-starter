"""Route backend HTTP endpoints."""

from django.urls import URLPattern, URLResolver
from django.urls import include, path


urlpatterns: list[URLPattern | URLResolver] = [
    path('api/health/', include('apps.system.api.urls')),
    path('api/', include('apps.identity.api.urls')),
]
