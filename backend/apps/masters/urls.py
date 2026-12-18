"""Module: masters / API routes.
Routes of this app, joined into the API table by apps/core/urls.py. Holds no logic.
Scope: infra
"""

from django.urls import path, re_path

from apps.masters import api, banktemplates, company_api, lists_api, settings_api

# Routes of this app.
urlpatterns = [
    path("masters", api.masters, name="masters"),
    path("masters/banks/<int:pk>/templates", banktemplates.add_template, name="bank-templates"),
    path(
        "masters/banks/<int:pk>/templates/<int:template_id>",
        banktemplates.remove_template,
        name="bank-template",
    ),
    re_path(
        r"^masters/(?P<kind>suppliers|banks|commodities|ports|vessels)/(?P<key>[^/]{1,40})$",
        api.master_save,
        name="master",
    ),
    path("rules", settings_api.rule_list, name="rules"),
    path("rules/<str:rule_id>", settings_api.rule_save, name="rule"),
    path("templates", settings_api.template_list, name="templates"),
    path("templates/<str:tid>", settings_api.template_save, name="template"),
    path("settings/lists", lists_api.lists, name="settings-lists"),
    path("settings/company", company_api.company, name="settings-company"),
]
