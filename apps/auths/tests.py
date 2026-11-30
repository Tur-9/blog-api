from django.test import TestCase

from apps.auths.models import User

PASSWORD = "StrongPass123!"


class UserManagerTests(TestCase):
    def test_create_user_lowercases_email_and_hashes_password(self) -> None:
        user = User.objects.create_user(
            email="Test.User@Example.COM",
            password=PASSWORD,
            first_name="Test",
            last_name="User",
        )

        self.assertEqual(user.email, "test.user@example.com")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_create_user_defaults(self) -> None:
        user = User.objects.create_user(email="user@example.com", password=PASSWORD)

        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_user_without_email_raises(self) -> None:
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password=PASSWORD)

    def test_create_superuser_sets_flags(self) -> None:
        admin = User.objects.create_superuser(email="admin@example.com", password=PASSWORD)

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_create_superuser_with_is_staff_false_raises(self) -> None:
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com", password=PASSWORD, is_staff=False
            )

    def test_login_field_is_email(self) -> None:
        self.assertEqual(User.USERNAME_FIELD, "email")
