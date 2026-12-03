#!/usr/bin/env bash
# Render build script: runs on every deploy.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Create the first admin automatically if these env vars are set (safe to re-run)
python manage.py ensure_admin
