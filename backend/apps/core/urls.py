"""Module: core / API URL table.
API routes for the core module; other modules add their routes here as they are built.
Scope: infra
"""

from django.urls import path

from apps.core import views

# Health check and current user.
urlpatterns = [
    path("health/", views.health, name="health"),
    path("me/", views.me, name="me"),
]
