# Trade to LC backend image (Django + gunicorn).
# One image serves two roles:
#   web    - the default command: migrate, timers, static files, then gunicorn on port 8000
#   worker - command override: python manage.py qcluster (django-q2 background jobs)
# Build: docker build -t trade-lc-backend ./backend

FROM python:3.12-slim

# Python writes logs at once and keeps no .pyc files; pip keeps no cache.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings \
    WEB_CONCURRENCY=3 \
    GUNICORN_TIMEOUT=120

WORKDIR /app

# Runtime packages first, so code changes do not reinstall them.
COPY requirements.txt /app/requirements.txt
RUN python -m pip install -r /app/requirements.txt

# Application code (.dockerignore keeps out .venv, media, maildrop, databases and .env).
COPY . /app

# Non-root user that owns the folders the app writes to.
# media: stored files (local disk stand-in for Blob Storage)
# maildrop: local mail folder (stand-in for Microsoft Graph)
# staticfiles: admin page styles, shared with the frontend container
RUN groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/media /app/maildrop/inbox /app/maildrop/outbox /app/staticfiles \
    && chown -R app:app /app/media /app/maildrop /app/staticfiles

USER app

# Collect static files at build time with a throwaway key (never used at run time).
RUN DJANGO_SECRET_KEY=build-only-throwaway-key DJANGO_DEBUG=false \
    python manage.py collectstatic --noinput

EXPOSE 8000

# Web start: database changes, background timers, static files (refreshes the shared volume),
# then gunicorn. Workers come from WEB_CONCURRENCY (3 when empty); the proxy in front sets X-Forwarded-Proto,
# and only that proxy can reach port 8000, so gunicorn trusts it (--forwarded-allow-ips).
CMD ["sh", "-c", "export WEB_CONCURRENCY=${WEB_CONCURRENCY:-3} && python manage.py migrate --noinput && python manage.py setup_schedules && python manage.py collectstatic --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --timeout ${GUNICORN_TIMEOUT:-120} --graceful-timeout 30 --keep-alive 5 --max-requests 1000 --max-requests-jitter 100 --forwarded-allow-ips '*' --access-logfile - --error-logfile -"]
