from typing import TYPE_CHECKING, Any

from django.contrib.auth.models import BaseUserManager

if TYPE_CHECKING:
    from apps.auths.models import User

EMAIL_REQUIRED_ERROR = "The email must be set."
SUPERUSER_STAFF_ERROR = "Superuser must have is_staff=True."
SUPERUSER_FLAG_ERROR = "Superuser must have is_superuser=True."


class UserManager(BaseUserManager):
    """Manager for the email-based custom user."""

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """Lowercase the whole email (Django's default lowercases only the domain)."""
        return super().normalize_email(email).strip().lower()

    def _create_user(self, email: str, password: str | None, **extra_fields: Any) -> "User":
        if not email:
            raise ValueError(EMAIL_REQUIRED_ERROR)
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)  # hashes the password
        user.save(using=self._db)
        return user

    def create_user(
        self, email: str, password: str | None = None, **extra_fields: Any
    ) -> "User":
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self, email: str, password: str | None = None, **extra_fields: Any
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_staff"] is not True:
            raise ValueError(SUPERUSER_STAFF_ERROR)
        if extra_fields["is_superuser"] is not True:
            raise ValueError(SUPERUSER_FLAG_ERROR)
        return self._create_user(email, password, **extra_fields)
