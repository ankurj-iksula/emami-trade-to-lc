"""Module: config / environment readers.
Small typed readers for environment variables so settings never parse strings inline.
Never holds secrets itself; values come only from the process environment or backend/.env.
Scope: infra
"""

import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

# Folder that holds manage.py and the optional .env file.
BACKEND_DIR = Path(__file__).resolve().parent.parent

# Words that count as "true" in an environment flag.
TRUE_WORDS = frozenset({"1", "true", "yes", "on"})


def load_env_file() -> None:
    """Purpose:  Load backend/.env into the process environment for local work.
    Inputs:   none.
    Output:   none.
    Errors:   none; a missing file is normal in Azure, where real variables are set.
    Security: secrets stay in .env, which git ignores (OWASP A02 security misconfiguration).
    Scope:    infra
    """
    # Values already set in the environment win over the file.
    load_dotenv(BACKEND_DIR / ".env", override=False)


def env_text(name: str, default: str = "") -> str:
    """Purpose:  Read one text setting from the environment.
    Inputs:   name - variable name; default - value when it is not set.
    Output:   the value with outer spaces removed.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Missing variables fall back to the default.
    return os.environ.get(name, default).strip()


def env_flag(name: str, default: bool = False) -> bool:
    """Purpose:  Read one on/off setting from the environment.
    Inputs:   name - variable name; default - value when it is not set.
    Output:   True when the value is one of the true words.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # An unset flag keeps its safe default.
    raw = env_text(name)
    # Compare without case so "True" and "true" behave the same.
    return raw.lower() in TRUE_WORDS if raw else default


def env_list(name: str, default: str = "") -> list[str]:
    """Purpose:  Read a comma-separated list setting from the environment.
    Inputs:   name - variable name; default - comma-separated text when it is not set.
    Output:   list of non-empty items.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Split on commas and drop empty items.
    return [item.strip() for item in env_text(name, default).split(",") if item.strip()]


# Host names that mean "this machine"; no TLS is asked for them.
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})


def database_settings(url: str) -> dict:
    """Purpose:  Build the Django database setting from a DATABASE_URL.
    Inputs:   url - postgres://user:password@host:port/name, or empty for local SQLite.
    Output:   the dict Django expects for DATABASES["default"].
    Errors:   none.
    Security: the password is read from the URL only, never logged (OWASP A09).
    Scope:    infra
    """
    # No URL means local development on a SQLite file; git ignores *.sqlite3.
    if not url:
        # One file next to manage.py.
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": BACKEND_DIR / "dev.sqlite3"}
    # Any URL means PostgreSQL.
    return postgres_settings(urlparse(url))


def text_or_empty(value) -> str:
    """Purpose:  Turn a missing URL part into empty text.
    Inputs:   value - one part of a parsed URL, or None.
    Output:   the part as text, or "" when it is missing.
    Errors:   none.
    Security: none.
    Scope:    infra
    """
    # Django wants text, never None.
    return "" if value is None else str(value)


def tls_options(host: str) -> dict:
    """Purpose:  Choose the TLS option for a database host.
    Inputs:   host - the database host name.
    Output:   {} for this machine, {"sslmode": "require"} for any other host.
    Errors:   none.
    Security: TLS is required for every host that is not this machine (OWASP A04 cryptographic failures).
    Scope:    infra
    """
    # Local databases run without TLS; all others must use it.
    return {} if host in LOCAL_HOSTS else {"sslmode": "require"}


def postgres_settings(parts) -> dict:
    """Purpose:  Build the PostgreSQL setting from a parsed DATABASE_URL.
    Inputs:   parts - the result of urlparse on the URL.
    Output:   the dict Django expects for a PostgreSQL database.
    Errors:   none.
    Security: the TLS rule comes from tls_options.
    Scope:    infra
    """
    # Host name, empty when the URL has none.
    host = text_or_empty(parts.hostname)
    # Database connection values.
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parts.path.lstrip("/"),
        "USER": text_or_empty(parts.username),
        "PASSWORD": text_or_empty(parts.password),
        "HOST": host,
        "PORT": text_or_empty(parts.port) or "5432",
        "OPTIONS": tls_options(host),
    }
