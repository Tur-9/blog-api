"""Local development settings: DEBUG on, SQLite."""
from settings import conf
from settings.base import *

DEBUG = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    },
}

# Set BLOG_SQL_LOGGING=true in settings/.env to see every SQL query (only works with DEBUG=True).
if conf.SQL_LOGGING:
    LOGGING["loggers"] = {
        "django.db.backends": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    }
