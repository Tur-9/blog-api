from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag

PASSWORD = "StrongPass123!"


class BlogModelsTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.author = User.objects.create_user(
            email="author@example.com",
            password=PASSWORD,
            first_name="Ann",
            last_name="Lee",
        )
        cls.category = Category.objects.create(name="Python", slug="python")

    def _create_post(self, **kwargs: object) -> Post:
        defaults = {
            "author": self.author,
            "title": "Hello",
            "slug": "hello",
            "body": "Body",
        }
        defaults.update(kwargs)
        return Post.objects.create(**defaults)

    def test_post_is_draft_by_default(self) -> None:
        post = self._create_post()

        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertEqual(str(post), "Hello")

    def test_post_tags_are_optional(self) -> None:
        post = self._create_post()
        post.tags.set([Tag.objects.create(name="tips", slug="tips")])

        self.assertEqual(post.tags.count(), 1)

    def test_deleting_category_keeps_post(self) -> None:
        post = self._create_post(category=self.category)

        self.category.delete()
        post.refresh_from_db()

        self.assertIsNone(post.category)

    def test_deleting_post_deletes_comments(self) -> None:
        post = self._create_post()
        Comment.objects.create(post=post, author=self.author, body="Nice")

        post.delete()

        self.assertEqual(Comment.objects.count(), 0)


class SeedCommandTests(TestCase):
    def _seed(self, *args: str) -> str:
        out = StringIO()
        call_command("seed", *args, stdout=out)
        return out.getvalue()

    def test_seed_creates_requested_amount_of_data(self) -> None:
        self._seed("--users=3", "--posts=5", "--comments=7")

        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Post.objects.count(), 5)
        self.assertEqual(Comment.objects.count(), 7)
        self.assertTrue(Category.objects.exists())
        self.assertTrue(Tag.objects.exists())

    def test_comments_are_only_on_published_posts(self) -> None:
        self._seed("--users=3", "--posts=10", "--comments=20")

        self.assertFalse(
            Comment.objects.filter(post__status=Post.Status.DRAFT).exists()
        )

    def test_seed_twice_does_not_crash(self) -> None:
        self._seed("--users=2", "--posts=3", "--comments=3")
        self._seed("--users=2", "--posts=3", "--comments=3")

        self.assertEqual(User.objects.count(), 4)
        self.assertEqual(Post.objects.count(), 6)

    def test_clear_keeps_superusers(self) -> None:
        User.objects.create_superuser(email="admin@example.com", password=PASSWORD)
        self._seed("--users=3", "--posts=3", "--comments=3")

        self._seed("--clear", "--users=1", "--posts=1", "--comments=1")

        self.assertTrue(User.objects.filter(email="admin@example.com").exists())
        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(Post.objects.count(), 1)

    def test_negative_number_raises(self) -> None:
        with self.assertRaises(CommandError):
            self._seed("--users=-1")

    def test_posts_without_users_raise(self) -> None:
        with self.assertRaises(CommandError):
            self._seed("--users=0", "--posts=3", "--comments=0")

    def test_comments_without_published_posts_raise(self) -> None:
        with self.assertRaises(CommandError):
            self._seed("--users=0", "--posts=0", "--comments=3")
