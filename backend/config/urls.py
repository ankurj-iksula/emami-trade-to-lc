"""Module: config / URL table.
Maps the API, and the admin pages on a developer machine, to their handlers. Holds no business logic.
Scope: infra
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from apps.core import session

# Admin pages for master data; the API under /api/.
# The API, always.
urlpatterns = [path("api/", include("apps.core.urls"))]
# The Django admin pages only on a developer machine, for superusers, signing in through the limited page.
if settings.DEBUG:
    # Superusers only.
    admin.site.has_permission = session.superuser_only
    # The admin's own password form is replaced by the limited one.
    urlpatterns += [
        path("admin/login/", RedirectView.as_view(url="/api/auth/login?next=/admin/")),
        path("admin/", admin.site.urls),
    ]
