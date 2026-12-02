"""Route service-level operational checks."""

from django.urls import path

from .views import LivenessView


urlpatterns = [
    path('live/', LivenessView.as_view(), name='backend-live'),
]
