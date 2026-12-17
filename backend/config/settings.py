"""Module: config / Django settings.
All settings for the Trade to LC backend. Values that differ by environment come from env.py readers.
Must never hold a secret value; secrets come from the environment (Azure Key Vault in production).
Scope: infra
"""

from django.core.exceptions import ImproperlyConfigured

from config.env import (
    BACKEND_DIR,
    database_settings,
    env_flag,
    env_list,
    env_text,
    load_env_file,
)

# Read backend/.env first so the readers below see local values.
load_env_file()

# Key used only on a developer machine when none is set.
DEV_ONLY_KEY = "local-development-only-key"
# Signing key; production gets it from Key Vault through the environment.
SECRET_KEY = env_text("DJANGO_SECRET_KEY") or DEV_ONLY_KEY
# Debug pages only on a developer machine.
DEBUG = env_flag("DJANGO_DEBUG", False)
# Outside a developer machine the app never starts with the public development key.
if not DEBUG and SECRET_KEY == DEV_ONLY_KEY:
    # Fail safe at start-up (OWASP A02 security misconfiguration).
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY: the app does not start without it when DEBUG is off.")
# Host names this app answers to.
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Django parts plus the project modules, one per scope step.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_q",
    "apps.core",
    "apps.masters",
    "apps.mailbox",
    "apps.extraction",
    "apps.trades",
    "apps.vessels",
    "apps.financing",
    "apps.lc",
    "apps.reports",
]

# Request pipeline; security middleware first.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Root URL table.
ROOT_URLCONF = "config.urls"
# Web server entry point.
WSGI_APPLICATION = "config.wsgi.application"

# Templates are used by the Django admin pages only.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# One database: SQLite locally, Azure Database for PostgreSQL in production.
DATABASES = {"default": database_settings(env_text("DATABASE_URL"))}
# Whole-number primary keys for every table.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Password rules for the local development sign-in; production signs in through Entra ID.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

# Screens and messages in English.
LANGUAGE_CODE = "en-us"
# Times shown in India time.
TIME_ZONE = "Asia/Kolkata"
# Text can be translated later without code changes.
USE_I18N = True
# Times stored in UTC in the database.
USE_TZ = True

# Address of static files for the admin pages.
STATIC_URL = "static/"
# Folder the static files are collected into.
STATIC_ROOT = BACKEND_DIR / "staticfiles"
# Local file storage when no Azure Blob connection is set.
MEDIA_ROOT = BACKEND_DIR / "media"

# API defaults: signed-in users only, paged lists (scale rule: every list is paginated).
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # Session cookie only; no session answers 401 so the screen signs in.
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.core.session.SessionWith401"],
    # JSON in and out only.
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "EXCEPTION_HANDLER": "apps.core.api.handle_error",
}

# Background jobs kept in the same database (no Redis, decided with the stack).
Q_CLUSTER = {
    "name": "trade_lc",
    "workers": 2,
    "timeout": 300,
    "retry": 360,
    "orm": "default",
}

# Session cookie only over HTTPS outside a developer machine (OWASP A02).
SESSION_COOKIE_SECURE = not DEBUG
# CSRF cookie only over HTTPS outside a developer machine (OWASP A02).
CSRF_COOKIE_SECURE = not DEBUG
# Scripts in the page cannot read the session cookie.
SESSION_COOKIE_HTTPONLY = True
# Other origins allowed to post forms, for example the local screen server; empty in production,
# where the screens and the API share one origin (OWASP A01 cross-site request forgery).
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

# Background jobs run inline when Q_SYNC is on (tests and quick local checks).
Q_CLUSTER["sync"] = env_flag("Q_SYNC", False)

# Outside services. Each empty value switches to its local stand-in (see apps/core/providers.py).
# Shared mailbox through Microsoft Graph.
GRAPH = {
    "tenant_id": env_text("GRAPH_TENANT_ID"),
    "client_id": env_text("GRAPH_CLIENT_ID"),
    "client_secret": env_text("GRAPH_CLIENT_SECRET"),
    "mailbox": env_text("GRAPH_MAILBOX"),
}
# Company email domain: outbound bank emails may copy only this domain and the bank's own.
COMPANY_MAIL_DOMAIN = env_text("COMPANY_MAIL_DOMAIN") or "emamiagrotech.com"
# Local mail folder used when Graph is not configured: drop .eml files in maildrop/inbox.
MAIL_DROP_DIR = BACKEND_DIR / "maildrop"
# Azure OpenAI deployments for classification and extraction.
AZURE_OPENAI = {
    "endpoint": env_text("AZURE_OPENAI_ENDPOINT"),
    "api_key": env_text("AZURE_OPENAI_API_KEY"),
    "api_version": env_text("AZURE_OPENAI_API_VERSION", "2024-10-21"),
    "classify_deployment": env_text("AZURE_OPENAI_CLASSIFY_DEPLOYMENT"),
    "extract_deployment": env_text("AZURE_OPENAI_EXTRACT_DEPLOYMENT"),
}
# Azure AI Document Intelligence for scanned pages and Word files.
DOCUMENT_INTELLIGENCE = {
    "endpoint": env_text("DOCINTEL_ENDPOINT"),
    "api_key": env_text("DOCINTEL_API_KEY"),
}
# Azure Blob Storage for every stored file.
BLOB_STORAGE = {
    "connection_string": env_text("AZURE_STORAGE_CONNECTION_STRING"),
    "container": env_text("AZURE_STORAGE_CONTAINER", "trade-lc"),
}
# Gotenberg service that turns Word files into PDF.
GOTENBERG_URL = env_text("GOTENBERG_URL")
# Seconds to wait for any outside service before giving up (scale rule: every call has a timeout).
OUTSIDE_CALL_TIMEOUT_SECONDS = 60
# Largest upload accepted from a user, in bytes (20 MB).
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

# Where the local sign-in page sends the user afterwards, when no "next" is given.
LOGIN_REDIRECT_URL = "/"
# The sign-in page.
LOGIN_URL = "/api/auth/login"
