"""Publish the curated account routes under one authentication path."""

from django.urls import include, path


urlpatterns = [
    path('auth/', include('apps.identity.api.urls.session_urls')),
    path('auth/', include('apps.identity.api.urls.account_urls')),
    path('auth/', include('apps.identity.api.urls.challenge_urls')),
    path('auth/', include('apps.identity.api.urls.factor_urls')),
    path('auth/', include('apps.identity.api.urls.management_urls')),
]
