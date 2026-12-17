"""Module: reports / API routes.
Routes of this app, joined into the API table by apps/core/urls.py. Holds no logic.
Scope: BRD S6-A01 to S6-A07; contract mis, reports, downloadReport, saveReportSchedule, exportView
"""

from django.urls import path, re_path

from apps.reports import api, mis

# Routes of this app (report ids and view names are checked against fixed lists in the views).
urlpatterns = [
    path("mis", mis.mis_view),
    path("reports", api.report_list),
    re_path(r"^reports/(?P<report_id>R\d{1,2})/excel$", api.report_excel),
    re_path(r"^reports/(?P<report_id>R\d{1,2})/schedule$", api.report_schedule),
    re_path(r"^exports/(?P<view>[a-z-]{1,20})$", api.export_view),
]
