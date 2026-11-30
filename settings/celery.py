"""Celery app. Start the worker with: celery -A settings worker --loglevel=info --pool=solo"""

import os

from celery import Celery

from settings.conf import get_settings_module

# The same settings module as manage.py: it depends on BLOG_ENV_ID.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", get_settings_module())

app = Celery("settings")
# Read every Django setting that starts with CELERY_ (CELERY_BROKER_URL -> broker_url).
app.config_from_object("django.conf:settings", namespace="CELERY")
# Find tasks.py in every app from INSTALLED_APPS.
app.autodiscover_tasks()
