#!/bin/sh
set -e

python manage.py migrate --noinput

if [ "${AUTO_SEED_DEMO:-false}" = "true" ] || [ "${AUTO_SEED_DEMO:-false}" = "True" ]; then
    python manage.py seed_demo
fi

exec daphne -b 0.0.0.0 -p "${PORT:-8000}" config.asgi:application
