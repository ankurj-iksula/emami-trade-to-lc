"""Module: lc / API routes.
Routes of this app, joined into the API table by apps/core/urls.py. Holds no logic.
Scope: infra
"""

from django.urls import path

from apps.lc import views

# Routes of this app.
urlpatterns = [
    path("lcs", views.lc_list, name="lcs"),
]
