from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from apps.auths.managers import UserManager

FIRST_NAME_MAX_LENGTH = 50
LAST_NAME_MAX_LENGTH = 50


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user that logs in with an email instead of a username."""

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=FIRST_NAME_MAX_LENGTH)
    last_name = models.CharField(max_length=LAST_NAME_MAX_LENGTH)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    EMAIL_FIELD = "email"
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self) -> str:
        return self.first_name

    def get_initials(self) -> str:
        """Two-letter initials for avatars; falls back to the first letter of the email."""
        initials = f"{self.first_name[:1]}{self.last_name[:1]}".upper()
        return initials or self.email[:1].upper()
