"""Module: core / API URL table.
Every API route, in the paths of frontend/API_CONTRACT.md (no trailing slash). Each app keeps its own
routes in its urls.py; this file only joins them. Holds no logic.
Scope: infra
"""

from django.urls import include, path

from apps.core import admin_api, session, views
from apps.trades import api as trades_api

# Routes owned by core and trades, then each app's own table.
urlpatterns = [
    path("health", views.health, name="health"),
    path("auth/login", session.sign_in, name="login"),
    path("auth/failed", session.sign_in_failed, name="login-failed"),
    path("auth/oidc/", include("mozilla_django_oidc.urls")),
    path("auth/logout", session.sign_out, name="logout"),
    path("me", views.me, name="me"),
    path("audit", views.audit_list, name="audit"),
    path("users", admin_api.user_list, name="users"),
    path("users/<str:pk>", admin_api.user_save, name="user"),
    path("roles", admin_api.roles_view, name="roles"),
    path("trades", trades_api.trade_list, name="trades"),
    path("trades/<int:pk>", trades_api.trade_view, name="trade"),
    path("trades/<int:pk>/actions", trades_api.trade_action, name="trade-actions"),
    path("", include("apps.mailbox.urls")),
    path("", include("apps.masters.urls")),
    path("", include("apps.plan.urls")),
    path("", include("apps.lc.urls")),
    path("", include("apps.reports.urls")),
]
