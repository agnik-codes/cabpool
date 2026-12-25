#!/usr/bin/env bash
# Render runs this on every deploy.
set -o errexit

uv sync --frozen
uv run python manage.py collectstatic --no-input
uv run python manage.py migrate
uv run python manage.py setup_coordinators
