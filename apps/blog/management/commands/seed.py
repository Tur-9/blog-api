import random
import time
from datetime import datetime, timedelta
from typing import Any

from faker import Faker

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.blog.models import POST_TITLE_MAX_LENGTH, Category, Comment, Post, Tag
from apps.blog.seed_data import CATEGORY_NAMES, SEED_EMAIL_DOMAIN, TAG_NAMES

User = get_user_model()

# Command arguments
DEFAULT_USERS = 20
DEFAULT_POSTS = 100
DEFAULT_COMMENTS = 500

# Users
SEED_PASSWORD = "SeedPass123!"
INACTIVE_USER_RATIO = 0.15
STAFF_USER_RATIO = 0.1

# Posts
PUBLISHED_POST_RATIO = 0.7
NO_CATEGORY_POST_RATIO = 0.1
MIN_TAGS_PER_POST = 0
MAX_TAGS_PER_POST = 5
TITLE_WORDS_COUNT = 6
MIN_PARAGRAPHS = 3
MAX_PARAGRAPHS = 6
DEFAULT_SLUG = "post"
SLUG_SUFFIX_RESERVE = 10  # room kept in the slug for "-123" style suffixes

# Dates: posts are spread over the last year
POST_HISTORY_DAYS = 365
EDITED_POST_RATIO = 0.3  # share of posts with updated_at later than created_at
MIN_EDIT_DELAY_DAYS = 1
MAX_EDIT_DELAY_DAYS = 30
SECONDS_PER_DAY = 24 * 60 * 60

# Comments
MIN_COMMENT_SENTENCES = 1
MAX_COMMENT_SENTENCES = 3

# Database
BULK_BATCH_SIZE = 500

# Summary output
SUMMARY_LABEL_WIDTH = 11
SUMMARY_MIN_NUMBER_WIDTH = 4


class Command(BaseCommand):
    help = "Fill the database with fake data."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--users", type=int, default=DEFAULT_USERS, help="Number of users to create"
        )
        parser.add_argument(
            "--posts", type=int, default=DEFAULT_POSTS, help="Number of posts to create"
        )
        parser.add_argument(
            "--comments", type=int, default=DEFAULT_COMMENTS, help="Number of comments to create"
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing data before seeding (superusers are kept)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        users_count: int = options["users"]
        posts_count: int = options["posts"]
        comments_count: int = options["comments"]
        clear: bool = options["clear"]

        started_at = time.perf_counter()
        now = timezone.now()  # one "now" for the whole run: no date is later than it
        published_count = self._published_count(posts_count, comments_count)
        self._validate(users_count, posts_count, comments_count, published_count, clear)

        fake = Faker()
        with transaction.atomic():
            if clear:
                self._clear()
            created_users = self._create_users(fake, users_count)
            created_categories = self._create_categories()
            created_tags = self._create_tags()
            new_posts = self._create_posts(fake, posts_count, published_count, now)
            created_comments = self._create_comments(fake, comments_count, new_posts, now)

        elapsed = time.perf_counter() - started_at
        self._print_summary(
            {
                "Users": created_users,
                "Categories": created_categories,
                "Tags": created_tags,
                "Posts": len(new_posts),
                "Comments": created_comments,
            },
            elapsed,
        )

    # ------------------------------------------------------------------ validation

    @staticmethod
    def _published_count(posts_count: int, comments_count: int) -> int:
        """How many of the new posts will be published (comments need at least one)."""
        published = round(posts_count * PUBLISHED_POST_RATIO)
        if comments_count > 0 and posts_count > 0:
            published = max(published, 1)
        return published

    @staticmethod
    def _validate(
        users_count: int,
        posts_count: int,
        comments_count: int,
        published_count: int,
        clear: bool,
    ) -> None:
        """Fail early, before anything is written to the database."""
        for option, value in (
            ("--users", users_count),
            ("--posts", posts_count),
            ("--comments", comments_count),
        ):
            if value < 0:
                raise CommandError(f"{option} must not be negative (got {value}).")

        # With --clear all non-superusers and all posts are deleted first.
        remaining_users = User.objects.filter(is_superuser=True) if clear else User.objects.all()
        if (posts_count > 0 or comments_count > 0) and users_count == 0:
            if not remaining_users.exists():
                raise CommandError(
                    "Posts and comments need users, but there are none. "
                    "Use --users N or create a user first."
                )

        if comments_count > 0:
            has_published = published_count > 0 or (
                not clear and Post.objects.filter(status=Post.Status.PUBLISHED).exists()
            )
            if not has_published:
                raise CommandError(
                    "Comments are added only to published posts, but there are none. "
                    "Use --posts N or publish a post first."
                )

    # ------------------------------------------------------------------ clearing

    def _clear(self) -> None:
        Comment.objects.all().delete()
        Post.objects.all().delete()
        Tag.objects.all().delete()
        Category.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()
        self.stdout.write("Existing data deleted (superusers kept).")

    # ------------------------------------------------------------------ creating

    def _create_users(self, fake: Faker, count: int) -> int:
        if count == 0:
            return 0

        used_emails = set(User.objects.values_list("email", flat=True))
        password = make_password(SEED_PASSWORD)  # hash once: hashing is slow on purpose

        users = []
        for _ in range(count):
            first_name = fake.first_name()
            last_name = fake.last_name()
            users.append(
                User(
                    email=self._unique_email(first_name, last_name, used_emails),
                    first_name=first_name,
                    last_name=last_name,
                    password=password,
                    is_active=random.random() >= INACTIVE_USER_RATIO,
                    is_staff=random.random() < STAFF_USER_RATIO,
                )
            )
        User.objects.bulk_create(users, batch_size=BULK_BATCH_SIZE)
        return len(users)

    def _create_categories(self) -> int:
        existing_names = set(Category.objects.values_list("name", flat=True))
        existing_slugs = set(Category.objects.values_list("slug", flat=True))
        categories = [
            Category(name=name, slug=slugify(name))
            for name in CATEGORY_NAMES
            if name not in existing_names and slugify(name) not in existing_slugs
        ]
        Category.objects.bulk_create(categories)
        return len(categories)

    def _create_tags(self) -> int:
        existing_names = set(Tag.objects.values_list("name", flat=True))
        existing_slugs = set(Tag.objects.values_list("slug", flat=True))
        tags = [
            Tag(name=name, slug=slugify(name))
            for name in TAG_NAMES
            if name not in existing_names and slugify(name) not in existing_slugs
        ]
        Tag.objects.bulk_create(tags)
        return len(tags)

    def _create_posts(
        self, fake: Faker, count: int, published_count: int, now: datetime
    ) -> list[Post]:
        if count == 0:
            return []

        author_ids = list(User.objects.values_list("id", flat=True))
        categories = list(Category.objects.all())
        tags = list(Tag.objects.all())
        used_slugs = set(Post.objects.values_list("slug", flat=True))

        statuses = [Post.Status.PUBLISHED] * published_count + [Post.Status.DRAFT] * (
            count - published_count
        )
        random.shuffle(statuses)

        posts = []
        for status in statuses:
            title = fake.sentence(nb_words=TITLE_WORDS_COUNT).rstrip(".")
            has_category = categories and random.random() >= NO_CATEGORY_POST_RATIO
            paragraphs = fake.paragraphs(nb=random.randint(MIN_PARAGRAPHS, MAX_PARAGRAPHS))
            posts.append(
                Post(
                    author_id=random.choice(author_ids),
                    title=title,
                    slug=self._unique_slug(title, used_slugs),
                    body="".join(f"<p>{paragraph}</p>" for paragraph in paragraphs),
                    category=random.choice(categories) if has_category else None,
                    status=status,
                )
            )
        Post.objects.bulk_create(posts, batch_size=BULK_BATCH_SIZE)

        # auto_now_add / auto_now overwrite our dates in bulk_create, but bulk_update keeps them:
        # so create first, then set the dates on the objects, then update them all at once.
        history_start = now - timedelta(days=POST_HISTORY_DAYS)
        for post in posts:
            post.created_at = self._random_moment_between(history_start, now)
            post.updated_at = self._updated_at(post.created_at, now)
        Post.objects.bulk_update(posts, ["created_at", "updated_at"], batch_size=BULK_BATCH_SIZE)

        # After bulk_create the posts have ids, so tags can be attached right away.
        max_tags = min(MAX_TAGS_PER_POST, len(tags))
        for post in posts:
            tags_count = random.randint(MIN_TAGS_PER_POST, max_tags)
            if tags_count:
                post.tags.set(random.sample(tags, tags_count))
        return posts

    def _create_comments(
        self, fake: Faker, count: int, new_posts: list[Post], now: datetime
    ) -> int:
        if count == 0:
            return 0

        author_ids = list(User.objects.values_list("id", flat=True))
        # Posts created in this run are still in memory (with their dates): no extra query.
        published_posts = [post for post in new_posts if post.status == Post.Status.PUBLISHED]
        if not published_posts:
            published_posts = list(
                Post.objects.filter(status=Post.Status.PUBLISHED).only("id", "created_at")
            )

        comments = []
        for _ in range(count):
            comments.append(
                Comment(
                    post=random.choice(published_posts),
                    author_id=random.choice(author_ids),
                    body=" ".join(
                        fake.sentences(
                            nb=random.randint(MIN_COMMENT_SENTENCES, MAX_COMMENT_SENTENCES)
                        )
                    ),
                )
            )
        Comment.objects.bulk_create(comments, batch_size=BULK_BATCH_SIZE)

        # A comment is written between its post and now.
        for comment in comments:
            comment.created_at = self._random_moment_between(comment.post.created_at, now)
        Comment.objects.bulk_update(comments, ["created_at"], batch_size=BULK_BATCH_SIZE)
        return len(comments)

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _unique_email(first_name: str, last_name: str, used_emails: set[str]) -> str:
        """Build ``first.last@domain``; add a number if the address is already taken."""
        local_part = f"{slugify(first_name)}.{slugify(last_name)}"
        email = f"{local_part}@{SEED_EMAIL_DOMAIN}"
        number = 1
        while email in used_emails:
            number += 1
            email = f"{local_part}{number}@{SEED_EMAIL_DOMAIN}"
        used_emails.add(email)
        return email

    @staticmethod
    def _unique_slug(title: str, used_slugs: set[str]) -> str:
        """Slugify the title; add ``-2``, ``-3``... if the slug is already taken."""
        base = slugify(title)[: POST_TITLE_MAX_LENGTH - SLUG_SUFFIX_RESERVE] or DEFAULT_SLUG
        slug = base
        number = 1
        while slug in used_slugs:
            number += 1
            slug = f"{base}-{number}"
        used_slugs.add(slug)
        return slug

    @staticmethod
    def _random_moment_between(start: datetime, end: datetime) -> datetime:
        """A random moment from ``start`` to ``end`` (both included)."""
        seconds = max(int((end - start).total_seconds()), 0)
        return start + timedelta(seconds=random.randint(0, seconds))

    @staticmethod
    def _updated_at(created_at: datetime, now: datetime) -> datetime:
        """About 30% of posts are edited 1-30 days later (never after now); the rest are not."""
        age_days = (now - created_at).days
        if random.random() >= EDITED_POST_RATIO or age_days < MIN_EDIT_DELAY_DAYS:
            return created_at  # not edited: updated_at must be EQUAL to created_at
        delay_days = random.randint(MIN_EDIT_DELAY_DAYS, min(MAX_EDIT_DELAY_DAYS, age_days))
        delay = timedelta(days=delay_days, seconds=random.randrange(SECONDS_PER_DAY))
        return min(created_at + delay, now)

    def _print_summary(self, created: dict[str, int], elapsed: float) -> None:
        number_width = max(
            SUMMARY_MIN_NUMBER_WIDTH, *(len(str(count)) for count in created.values())
        )
        for name, count in created.items():
            label = f"{name}:"
            self.stdout.write(
                self.style.SUCCESS(f"{label:<{SUMMARY_LABEL_WIDTH}}{count:>{number_width}} created")
            )
        self.stdout.write(self.style.SUCCESS(f"Done in {elapsed:.2f} seconds"))
