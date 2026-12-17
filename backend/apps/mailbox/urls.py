"""Module: mailbox / API routes.
Mailbox, settings, file and upload routes, joined into the API table by apps/core/urls.py. Holds no logic.
Scope: infra
"""

from django.urls import path

from apps.mailbox import api, files, uploads

# Routes of this app.
urlpatterns = [
    path("files/<str:file_id>", files.stored_file, name="file"),
    path("mails", api.mail_list, name="mails"),
    path("mails/process", api.process_mails, name="mails-process"),
    path("mails/<str:mail_id>", api.mail_update, name="mail"),
    path("mailbox/sync", api.sync_mailbox, name="mailbox-sync"),
    path("settings/mailbox", api.mailbox_settings, name="settings-mailbox"),
    path("settings/thresholds", api.save_thresholds, name="settings-thresholds"),
    path("uploads", uploads.upload, name="uploads"),
]
