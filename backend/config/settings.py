"""Module: config / Django settings.
All settings for the Trade to LC backend. Values that differ by environment come from env.py readers.
Must never hold a secret value; secrets come from the environment (Azure Key Vault in production).
Scope: infra
"""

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

# Signing key; production gets it from Key Vault through the environment.
SECRET_KEY = env_text("DJANGO_SECRET_KEY", "local-development-only-key")
# Debug pages only on a developer machine.
DEBUG = env_flag("DJANGO_DEBUG", False)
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
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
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
