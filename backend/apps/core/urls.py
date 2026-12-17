"""Module: core / API URL table.
Every API route of the application, grouped by step. Holds no logic.
Scope: infra
"""

from django.urls import path

from apps.core import views
from apps.extraction import api as extraction_api
from apps.mailbox import api as mailbox_api
from apps.trades import api as trades_api

# Routes by step.
urlpatterns = [
    path("health/", views.health, name="health"),
    path("me/", views.me, name="me"),
    path("inbox/", mailbox_api.inbox, name="inbox"),
    path("inbox/poll/", mailbox_api.poll_now, name="inbox-poll"),
    path("files/<int:pk>/", mailbox_api.attachment_file, name="file"),
    path("extractions/<int:pk>/", extraction_api.extraction_detail, name="extraction"),
    path("fields/<int:pk>/", extraction_api.field_edit, name="field-edit"),
    path("fields/<int:pk>/decide/", extraction_api.field_decide, name="field-decide"),
    path("trades/", trades_api.trade_list, name="trades"),
    path("trades/<int:pk>/", trades_api.trade_detail, name="trade"),
    path("trades/<int:pk>/confirmation/<str:action>/", trades_api.confirmation_action, name="tc-action"),
    path("trades/<int:pk>/contract/<str:action>/", trades_api.contract_action, name="sc-action"),
    path("recon-lines/<int:pk>/accept/", trades_api.accept_line, name="recon-accept"),
    path("contracts/upload/", trades_api.contract_upload, name="contract-upload"),
]
