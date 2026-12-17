"""Module: config / URL table.
Maps the admin pages and the API to their handlers. Holds no business logic.
Scope: infra
"""

from django.contrib import admin
from django.urls import include, path

# Admin pages for master data; the API under /api/.
urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.core.urls")),
]
