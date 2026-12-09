#!/bin/sh
set -eu

export DJANGO_ENV=production
exec gunicorn config.wsgi:application --chdir /app/backend \
    --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 60 --forwarded-allow-ips ""
