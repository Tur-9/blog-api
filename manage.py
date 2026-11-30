#!/usr/bin/env python
"""Django's command-line utility. Picks the settings module from BLOG_ENV_ID in settings/.env."""
import os
import sys

from settings.conf import get_settings_module


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", get_settings_module())
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Is it installed and is your virtual environment active? "
            "Run: pip install -r requirements/dev.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
