"""Tests for the ORM queries (Homework 3), the dates of the seed command and ``queries``."""
from datetime import date, datetime, timedelta
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import F
from django.test import TestCase
from django.utils import timezone
from django.utils.text import slugify

from apps.auths.models import User
from apps.blog import queries
from apps.blog.models import Category, Comment, Post, Tag

PASSWORD = "StrongPass123!"
PUBLISHED = Post.Status.PUBLISHED
DRAFT = Post.Status.DRAFT

SEED_POSTS = 200
EDITED_SHARE_MIN = 30  # 30% of 200 posts is 60; the range is wide, so the test never flakes
EDITED_SHARE_MAX = 90
YEAR_DAYS = 366


def make_user(email: str, **kwargs: object) -> User:
    return User.objects.create_user(
        email=email, password=PASSWORD, first_name="First", last_name="Last", **kwargs
    )


def make_post(
    author: User,
    title: str,
    status: str = PUBLISHED,
    category: Category | None = None,
    tags: tuple[Tag, ...] = (),
    created_at: datetime | None = None,
) -> Post:
    post = Post.objects.create(
        author=author,
        title=title,
        slug=slugify(title),
        body="Body",
        status=status,
        category=category,
    )
    if tags:
        post.tags.set(tags)
    if created_at:  # auto_now_add ignores a date given to create(): update() keeps it
        Post.objects.filter(pk=post.pk).update(created_at=created_at, updated_at=created_at)
    post.refresh_from_db()
    return post


def make_comment(post: Post, author: User, created_at: datetime | None = None) -> Comment:
    comment = Comment.objects.create(post=post, author=author, body="Comment")
    if created_at:
        Comment.objects.filter(pk=comment.pk).update(created_at=created_at)
    return comment


class QueriesTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.alice = make_user("alice@example.com")
        cls.bob = make_user("bob@example.com", is_staff=True)
        cls.carol = make_user("carol@example.com", is_active=False)
        cls.python = Category.objects.create(name="Python", slug="python")
        cls.django = Category.objects.create(name="Django", slug="django")
        cls.tag_one = Tag.objects.create(name="One", slug="one")
        cls.tag_two = Tag.objects.create(name="Two", slug="two")
        cls.now = timezone.now()

    # ---- Level 1-3

    def test_post_by_slug(self) -> None:
        post = make_post(self.alice, "Hello world")

        self.assertEqual(queries.post_by_slug("hello-world"), post)
        self.assertIsNone(queries.post_by_slug("missing"))

    def test_active_users_count_skips_staff_and_inactive(self) -> None:
        self.assertEqual(queries.active_users_count(), 1)  # only alice

    def test_has_drafts(self) -> None:
        self.assertFalse(queries.has_drafts())
        make_post(self.alice, "Draft post", status=DRAFT)
        self.assertTrue(queries.has_drafts())

    def test_published_posts_page(self) -> None:
        for number in range(12):
            make_post(self.alice, f"Post {number}")

        self.assertEqual(len(queries.published_posts_page(1)), 10)
        self.assertEqual(len(queries.published_posts_page(2)), 2)
        with self.assertRaises(ValueError):
            queries.published_posts_page(0)

    def test_posts_between_includes_the_end_day(self) -> None:
        late = timezone.make_aware(datetime(2025, 3, 10, 18, 30))
        post = make_post(self.alice, "Late post", created_at=late)

        found = queries.posts_between(date(2025, 3, 1), date(2025, 3, 10))

        self.assertIn(post, found)

    def test_users_with_published_posts_returns_each_user_once(self) -> None:
        for number in range(3):
            make_post(self.alice, f"Post {number}")

        self.assertEqual(queries.users_with_published_posts().count(), 1)

    def test_posts_with_both_tags(self) -> None:
        both = make_post(self.alice, "Both", tags=(self.tag_one, self.tag_two))
        make_post(self.alice, "Only one", tags=(self.tag_one,))

        self.assertEqual(list(queries.posts_with_both_tags("one", "two")), [both])

    def test_users_without_comments(self) -> None:
        post = make_post(self.alice, "Post")
        make_comment(post, self.bob)

        emails = set(queries.users_without_comments().values_list("email", flat=True))

        self.assertEqual(emails, {"alice@example.com", "carol@example.com"})

    # ---- Level 4-6

    def test_published_posts_missing_info_has_no_repeated_rows(self) -> None:
        # a post with a category and two tags is NOT missing anything
        make_post(self.alice, "Complete", category=self.python, tags=(self.tag_one, self.tag_two))
        # no category, two tags: the JOIN gives 2 rows, distinct() must give 1
        no_category = make_post(self.alice, "No category", tags=(self.tag_one, self.tag_two))

        self.assertEqual(list(queries.published_posts_missing_info()), [no_category])

    def test_comments_by_post_author(self) -> None:
        post = make_post(self.alice, "Post")
        own = make_comment(post, self.alice)
        make_comment(post, self.bob)

        self.assertEqual(list(queries.comments_by_post_author()), [own])

    def test_comments_before_post_finds_a_wrong_date(self) -> None:
        post = make_post(self.alice, "Post", created_at=self.now)
        make_comment(post, self.bob, created_at=self.now - timedelta(days=1))

        self.assertEqual(queries.comments_before_post().count(), 1)

    def test_published_authors_emails_are_unique_and_sorted(self) -> None:
        make_post(self.bob, "One")
        make_post(self.alice, "Two")
        make_post(self.alice, "Three")

        self.assertEqual(
            queries.published_authors_emails(), ["alice@example.com", "bob@example.com"]
        )

    def test_published_posts_overview_uses_uncategorized(self) -> None:
        make_post(self.alice, "No category")

        overview = queries.published_posts_overview()

        self.assertEqual(
            overview,
            [
                {
                    "title": "No category",
                    "author_email": "alice@example.com",
                    "category_name": "Uncategorized",
                }
            ],
        )

    def test_posts_stats(self) -> None:
        make_post(self.alice, "Published")
        make_post(self.alice, "Draft", status=DRAFT)

        with self.assertNumQueries(1):
            stats = queries.posts_stats()

        self.assertEqual((stats["total"], stats["published"], stats["drafts"]), (2, 1, 1))

    def test_average_comments_counts_posts_without_comments(self) -> None:
        first = make_post(self.alice, "First")
        make_post(self.alice, "Second")
        make_comment(first, self.bob)

        self.assertEqual(queries.average_comments_per_post(), 0.5)  # 1 comment / 2 posts

    def test_average_comments_without_posts_is_zero(self) -> None:
        self.assertEqual(queries.average_comments_per_post(), 0.0)

    # ---- Level 7-8

    def test_categories_with_published_count_keeps_empty_categories(self) -> None:
        make_post(self.alice, "Only draft", status=DRAFT, category=self.python)
        make_post(self.alice, "Published", category=self.django)

        counts = {c.name: c.published_count for c in queries.categories_with_published_count()}

        self.assertEqual(counts, {"Django": 1, "Python": 0})

    def test_users_activity_numbers_are_not_multiplied(self) -> None:
        own_posts = [make_post(self.alice, f"Alice {number}") for number in range(2)]
        bobs_post = make_post(self.bob, "Bob")
        for _ in range(3):
            make_comment(bobs_post, self.alice)

        alice = queries.users_activity().get(email="alice@example.com")

        self.assertEqual((alice.post_count, alice.comment_count), (len(own_posts), 3))

    def test_search_users_by_full_name(self) -> None:
        john = User.objects.create_user(
            email="john@example.com", password=PASSWORD, first_name="John", last_name="Smith"
        )

        self.assertEqual(list(queries.search_users_by_full_name("JOHN smi")), [john])

    def test_posts_with_popularity(self) -> None:
        hot = make_post(self.alice, "Hot")
        normal = make_post(self.alice, "Normal")
        make_post(self.alice, "Quiet")
        for _ in range(10):
            make_comment(hot, self.bob)
        for _ in range(3):
            make_comment(normal, self.bob)

        popularity = {p.title: p.popularity for p in queries.posts_with_popularity()}

        self.assertEqual(popularity, {"Hot": "hot", "Normal": "normal", "Quiet": "quiet"})

    # ---- Level 9

    def test_get_or_create_tag_does_not_create_a_second_tag(self) -> None:
        tag, created = queries.get_or_create_tag("Django ORM")
        same_tag, created_again = queries.get_or_create_tag("django orm")

        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(tag, same_tag)

    def test_publish_old_drafts_uses_one_query(self) -> None:
        old = make_post(self.alice, "Old", status=DRAFT, created_at=self.now - timedelta(days=40))
        fresh = make_post(self.alice, "Fresh", status=DRAFT)

        with self.assertNumQueries(1):
            changed = queries.publish_old_drafts(30)

        old.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(changed, 1)
        self.assertEqual((old.status, fresh.status), (PUBLISHED, DRAFT))

    def test_tag_category_posts_does_not_add_a_tag_twice(self) -> None:
        make_post(self.alice, "Has tag", category=self.python, tags=(self.tag_one,))
        make_post(self.alice, "No tag", category=self.python)
        make_post(self.alice, "Other category", category=self.django)

        total = queries.tag_category_posts("python", "one")

        self.assertEqual(total, 2)
        self.assertEqual(self.tag_one.posts.count(), 2)

    def test_merge_categories(self) -> None:
        make_post(self.alice, "One", category=self.python)
        make_post(self.alice, "Two", category=self.python)

        moved = queries.merge_categories("python", "django")

        self.assertEqual(moved, 2)
        self.assertEqual(self.django.posts.count(), 2)
        self.assertFalse(Category.objects.filter(slug="python").exists())

    def test_merge_category_with_itself_raises(self) -> None:
        with self.assertRaises(ValueError):
            queries.merge_categories("python", "python")

    def test_delete_inactive_users_comments(self) -> None:
        post = make_post(self.alice, "Post")
        make_comment(post, self.carol)  # inactive
        make_comment(post, self.bob)

        deleted = queries.delete_inactive_users_comments()

        self.assertEqual(deleted, 1)
        self.assertEqual(Comment.objects.count(), 1)

    # ---- Level 10

    def test_published_feed_uses_one_query(self) -> None:
        make_post(self.alice, "With category", category=self.python)
        make_post(self.alice, "Without category")
        make_post(self.alice, "Draft", status=DRAFT)

        with self.assertNumQueries(1):
            lines = queries.published_feed()

        self.assertEqual(len(lines), 2)
        self.assertIn("Without category | alice@example.com | Uncategorized", lines)

    def test_newest_posts_with_tags_uses_two_queries(self) -> None:
        make_post(self.alice, "Tagged", tags=(self.tag_one, self.tag_two))
        make_post(self.alice, "Plain")

        with self.assertNumQueries(2):
            lines = queries.newest_posts_with_tags()

        self.assertIn("Tagged: One, Two", lines)

    def test_categories_with_published_posts_has_no_drafts(self) -> None:
        make_post(self.alice, "Published", category=self.python)
        make_post(self.alice, "Draft", status=DRAFT, category=self.python)

        with self.assertNumQueries(2):
            result = queries.categories_with_published_posts()

        self.assertEqual(result, {"Django": [], "Python": ["Published"]})

    # ---- Level 11

    def test_posts_with_last_comment(self) -> None:
        with_comments = make_post(self.alice, "With comments")
        make_post(self.alice, "Without comments")
        old = make_comment(with_comments, self.bob, created_at=self.now - timedelta(days=2))
        new = make_comment(with_comments, self.bob, created_at=self.now - timedelta(days=1))
        Comment.objects.filter(pk=old.pk).update(body="old")
        Comment.objects.filter(pk=new.pk).update(body="new")

        with self.assertNumQueries(1):
            last = {p.title: p.last_comment for p in queries.posts_with_last_comment()}

        self.assertEqual(last, {"With comments": "new", "Without comments": None})

    def test_posts_with_staff_comments_has_no_repeated_rows(self) -> None:
        post = make_post(self.alice, "Post")
        other = make_post(self.alice, "Other")
        make_comment(post, self.bob)  # bob is staff
        make_comment(post, self.bob)
        make_comment(other, self.alice)

        self.assertEqual(list(queries.posts_with_staff_comments()), [post])

    def test_users_with_draft_as_latest_post(self) -> None:
        make_post(self.alice, "Old", created_at=self.now - timedelta(days=5))
        make_post(self.alice, "Newest draft", status=DRAFT, created_at=self.now - timedelta(days=1))
        make_post(self.bob, "Old draft", status=DRAFT, created_at=self.now - timedelta(days=5))
        make_post(self.bob, "Newest published", created_at=self.now - timedelta(days=1))

        users = list(queries.users_with_draft_as_latest_post())

        self.assertEqual(users, [self.alice])
        self.assertEqual(users[0].latest_post_status, "draft")


class SeedDatesAndQueriesCommandTests(TestCase):
    def _call(self, command: str, *args: str) -> str:
        out = StringIO()
        call_command(command, *args, stdout=out)
        return out.getvalue()

    def test_seed_spreads_dates_over_one_year(self) -> None:
        self._call("seed", "--users=5", f"--posts={SEED_POSTS}", "--comments=300")
        now = timezone.now()

        self.assertFalse(
            Post.objects.filter(created_at__lt=now - timedelta(days=YEAR_DAYS)).exists()
        )
        self.assertFalse(Post.objects.filter(updated_at__lt=F("created_at")).exists())
        self.assertFalse(Post.objects.filter(updated_at__gt=now).exists())
        self.assertEqual(queries.comments_before_post().count(), 0)  # query 26 must be empty

        edited = queries.edited_posts().count()  # query 24: about 30%
        self.assertTrue(EDITED_SHARE_MIN <= edited <= EDITED_SHARE_MAX, edited)
        # not edited posts have updated_at EQUAL to created_at
        self.assertEqual(Post.objects.exclude(updated_at=F("created_at")).count(), edited)

    def test_queries_command_prints_the_number_of_sql_queries(self) -> None:
        output = self._call("queries", "--number", "6")

        self.assertIn("#6 has_drafts — 1 SQL query", output)

    def test_queries_command_prints_sql(self) -> None:
        output = self._call("queries", "--number", "6", "--sql")

        self.assertIn("SELECT", output)

    def test_unknown_query_number_raises(self) -> None:
        with self.assertRaises(CommandError):
            self._call("queries", "--number", "99")

    def test_all_queries_run_on_an_empty_database(self) -> None:
        output = self._call("queries")

        self.assertIn("#1 categories_by_name", output)
        self.assertIn("#50 users_with_draft_as_latest_post", output)
        self.assertNotIn("#41 publish_old_drafts", output)  # 40-44 change the data

    def test_all_queries_run_on_seeded_data(self) -> None:
        self._call("seed", "--users=10", "--posts=40", "--comments=80")

        output = self._call("queries")

        self.assertIn("#47 categories_with_published_posts", output)

    def test_write_query_runs_with_number(self) -> None:
        self._call("seed", "--users=5", "--posts=20", "--comments=20")

        output = self._call("queries", "--number", "41")

        self.assertIn("#41 publish_old_drafts", output)
