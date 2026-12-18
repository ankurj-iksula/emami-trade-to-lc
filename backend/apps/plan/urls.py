"""Module: plan / API routes.
Scope: docs/api/LC_PLAN_API.md
"""

from django.urls import path

from apps.plan import views

# Below /api/.
urlpatterns = [
    # The whole plan.
    path("plan", views.plan, name="plan"),
    # One line with its history.
    path("plan/lines/<int:pk>", views.line_detail, name="plan-line"),
    # The columns of a version.
    path("plan/versions/<int:pk>/columns", views.version_columns, name="plan-columns"),
    # Every change.
    path("plan/actions", views.plan_action, name="plan-actions"),
]
