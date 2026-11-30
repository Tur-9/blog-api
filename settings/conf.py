"""Reads configuration from ``settings/.env`` (or the process environment).

All variables are prefixed with ``BLOG_`` so they don't clash with other projects.
This module must not import Django: ``manage.py`` uses it to pick the settings module.
"""

from pathlib import Path

from decouple import Config, Csv, RepositoryEmpty, RepositoryEnv

CONF_DIR = Path(__file__).resolve().parent
ENV_FILE = CONF_DIR / ".env"

ENV_LOCAL = "local"
ENV_PROD = "prod"
SETTINGS_MODULES: dict[str, str] = {
    ENV_LOCAL: "settings.env.local",
    ENV_PROD: "settings.env.prod",
}

DEFAULT_ALLOWED_HOSTS = "localhost,127.0.0.1"
DEFAULT_DB_HOST = "localhost"
DEFAULT_DB_PORT = 5432
DEFAULT_GITHUB_REPO_URL = "https://github.com"
DEFAULT_REDIS_URL = "redis://localhost:6379/0"

# Real environment variables take priority over the .env file.
config = Config(RepositoryEnv(str(ENV_FILE)) if ENV_FILE.is_file() else RepositoryEmpty())

ENV_ID: str = config("BLOG_ENV_ID", default=ENV_LOCAL)
SECRET_KEY: str = config("BLOG_SECRET_KEY")
ALLOWED_HOSTS: list[str] = config("BLOG_ALLOWED_HOSTS", default=DEFAULT_ALLOWED_HOSTS, cast=Csv())

# Link shown in the admin site dropdown
GITHUB_REPO_URL: str = config("BLOG_GITHUB_REPO_URL", default=DEFAULT_GITHUB_REPO_URL)

# Print every SQL query to the console (local only, handy for finding N+1)
SQL_LOGGING: bool = config("BLOG_SQL_LOGGING", default=False, cast=bool)

# Redis: the cache and the Celery broker
REDIS_URL: str = config("BLOG_REDIS_URL", default=DEFAULT_REDIS_URL)


# PostgreSQL (used by settings.env.prod)
DB_NAME: str = config("BLOG_DB_NAME", default="")
DB_USER: str = config("BLOG_DB_USER", default="")
DB_PASSWORD: str = config("BLOG_DB_PASSWORD", default="")
DB_HOST: str = config("BLOG_DB_HOST", default=DEFAULT_DB_HOST)
DB_PORT: int = config("BLOG_DB_PORT", default=DEFAULT_DB_PORT, cast=int)


def get_settings_module() -> str:
    """Return the dotted path of the settings module for the current ``BLOG_ENV_ID``."""
    try:
        return SETTINGS_MODULES[ENV_ID]
    except KeyError:
        allowed = ", ".join(SETTINGS_MODULES)
        raise ValueError(f"BLOG_ENV_ID must be one of: {allowed}. Got: {ENV_ID!r}") from None
