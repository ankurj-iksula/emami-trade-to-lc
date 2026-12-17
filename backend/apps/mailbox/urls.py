"""Module: mailbox / API routes.
Mailbox, file and upload routes, joined into the API table by apps/core/urls.py. Holds no logic.
Scope: infra
"""

from django.urls import path

from apps.mailbox import api

# Routes of this app.
urlpatterns = [
    path("files/<int:pk>", api.attachment_file, name="file"),
]
