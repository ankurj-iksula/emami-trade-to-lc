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
    "apps.plan",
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
# Behind Caddy, nginx or Azure the browser's HTTPS is told by this header, so links such as the
# Microsoft sign-in callback are built with https (the proxies set it; clients cannot reach gunicorn).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Errors and warnings go to the console, where docker compose logs and Azure logs collect them.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}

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
# True lets an LC pack be submitted with Word files only. A developer machine has no PDF service, so it
# is on there; without DEBUG it is always off, whatever the environment says (default Q-S5-M05-1).
LC_WORD_ONLY = DEBUG and env_flag("LC_WORD_ONLY", True)
# Seconds to wait for any outside service before giving up (scale rule: every call has a timeout).
OUTSIDE_CALL_TIMEOUT_SECONDS = 60
# Largest upload accepted from a user, in bytes (20 MB).
MAX_UPLOAD_BYTES = 20 * 1024 * 1024

# Where the local sign-in page sends the user afterwards, when no "next" is given.
LOGIN_REDIRECT_URL = "/"
# The sign-in page.
LOGIN_URL = "/api/auth/login"
# A session lasts one working day (8 hours), then the user signs in again (OWASP A07).
SESSION_COOKIE_AGE = 8 * 60 * 60

# Microsoft Entra ID sign-in (mozilla-django-oidc, D19 and D25). Empty values switch it off.
OIDC_TENANT_ID = env_text("OIDC_TENANT_ID")
# App registration id.
OIDC_RP_CLIENT_ID = env_text("OIDC_RP_CLIENT_ID")
# App registration secret, from Key Vault in production.
OIDC_RP_CLIENT_SECRET = env_text("OIDC_RP_CLIENT_SECRET")
# On only when all three are set.
ENTRA_SIGN_IN = bool(OIDC_TENANT_ID and OIDC_RP_CLIENT_ID and OIDC_RP_CLIENT_SECRET)
# Emami's own tenant; accounts of other tenants are refused.
OIDC_AUTHORITY = f"https://login.microsoftonline.com/{OIDC_TENANT_ID or 'not-set'}"
# Where Microsoft asks the user to sign in.
OIDC_OP_AUTHORIZATION_ENDPOINT = f"{OIDC_AUTHORITY}/oauth2/v2.0/authorize"
# Where the code is changed for tokens.
OIDC_OP_TOKEN_ENDPOINT = f"{OIDC_AUTHORITY}/oauth2/v2.0/token"
# Required by the library; the verified ID token's claims are used instead (apps/core/entra.py).
OIDC_OP_USER_ENDPOINT = "https://graph.microsoft.com/oidc/userinfo"
# Keys that sign Emami's tokens.
OIDC_OP_JWKS_ENDPOINT = f"{OIDC_AUTHORITY}/discovery/v2.0/keys"
# Microsoft signs ID tokens with RS256.
OIDC_RP_SIGN_ALGO = "RS256"
# Name and work email only.
OIDC_RP_SCOPES = "openid email profile"
# Only users an administrator created can sign in; none is made on first sign-in (D25).
OIDC_CREATE_USER = False
# Seconds to wait for Microsoft (every outside call has a timeout).
OIDC_TIMEOUT = 30
# Page shown when Microsoft sign-in fails or the account is not set up.
LOGIN_REDIRECT_URL_FAILURE = "/api/auth/failed"
# Password sign-in for a workshop server where Entra ID is not set up yet; DEBUG stays off there.
DEMO_SIGN_IN = env_flag("DEMO_SIGN_IN", False)
# Password sign-in only on a developer machine or a workshop server (D25).
PASSWORD_SIGN_IN = DEBUG or DEMO_SIGN_IN
# Entra ID first, then passwords where allowed; with neither, nobody can sign in (fail safe).
AUTHENTICATION_BACKENDS = ["apps.core.entra.EntraBackend"] * ENTRA_SIGN_IN + [
    "django.contrib.auth.backends.ModelBackend"
] * PASSWORD_SIGN_IN
