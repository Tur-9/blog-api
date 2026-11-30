# Load the Celery app when Django starts, so @shared_task uses it.
from settings.celery import app as celery_app

__all__ = ("celery_app",)
