"""Module: config / test settings.
pytest uses this module (see pytest.ini). It pins the values the tests depend on before the normal
settings read backend/.env, so a developer's .env (for example Q_SYNC=true for the demo, or real
Azure keys) never changes a test result. backend/.env never overrides the process environment.
Scope: tooling
"""

import os

# Settings the tests need, whatever backend/.env says: queued jobs, and every local stand-in.
PINNED = {
    "Q_SYNC": "false",
    "GOTENBERG_URL": "",
    "GRAPH_TENANT_ID": "",
    "GRAPH_CLIENT_ID": "",
    "GRAPH_CLIENT_SECRET": "",
    "AZURE_OPENAI_ENDPOINT": "",
    "AZURE_OPENAI_API_KEY": "",
    "DOCINTEL_ENDPOINT": "",
    "DOCINTEL_API_KEY": "",
    "AZURE_STORAGE_CONNECTION_STRING": "",
    "OIDC_TENANT_ID": "",
    "OIDC_RP_CLIENT_ID": "",
    "OIDC_RP_CLIENT_SECRET": "",
    "DEMO_SIGN_IN": "true",
}

# Pin each one in the process environment.
os.environ.update(PINNED)
# A signing key for test runs only, when none is set (the app refuses the development key with DEBUG off).
os.environ.setdefault("DJANGO_SECRET_KEY", "test-run-only-key")

# The normal settings, now reading the pinned values.
from config.settings import *  # noqa: E402, F403 - settings module pattern

# Tests run without a PDF service; the tests of the PDF rule switch this off themselves.
LC_WORD_ONLY = True
