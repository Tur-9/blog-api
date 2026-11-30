from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.db.models import Count, QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.utils.text import slugify

from apps.auths.models import User
from apps.blog.models import Post
from apps.blog.queries import QUERIES
from apps.blog.seed_data import CATEGORY_NAMES, SEED_EMAIL_DOMAIN, TAG_NAMES

# Queries 40-44 change the data: they run only with --number
WRITE_QUERIES = frozenset(range(40, 45))
PREVIEW_ROWS = 5

# Values for the sample arguments
FALLBACK_WORD = "a"
FALLBACK_SLUG = "no-such-post"
FALLBACK_EMAIL = "nobody@example.com"
FALLBACK_NAME_SEARCH = "a b"
SAMPLE_PAGE = 2
SAMPLE_DAYS = 30
BETWEEN_START_DAYS_AGO = 60
BETWEEN_END_DAYS_AGO = 30
SAMPLE_MIN_TAG_POSTS = 3
SAMPLE_NEW_TAG = "Django ORM"
SAMPLE_PUBLISH_DAYS = 30
NAME_SEARCH_LAST_NAME_LETTERS = 3
TAGS_FOR_QUERY_21 = 2


def build_query_arguments() -> dict[int, dict[str, Any]]:
    """Sample arguments for the queries that need them: ``{number: {argument: value}}``.

    The values give non-empty results: slugs come from the seed lists,
    emails, titles and tags are taken from the database.
    """
    first_tag, second_tag = _two_tags_of_one_post()
    year, month = _newest_post_month()
    today = timezone.localdate()
    python_slug, django_slug = slugify(CATEGORY_NAMES[0]), slugify(CATEGORY_NAMES[1])
    testing_slug, career_slug = slugify(CATEGORY_NAMES[5]), slugify(CATEGORY_NAMES[6])
    title_word = _title_word()

    return {
        4: {"slug": Post.objects.values_list("slug", flat=True).first() or FALLBACK_SLUG},
        7: {"page": SAMPLE_PAGE},
        8: {"word": title_word},
        9: {"domain": SEED_EMAIL_DOMAIN},
        11: {"slugs": [python_slug, django_slug]},
        12: {"year": year, "month": month},
        13: {"days": SAMPLE_DAYS},
        14: {
            "start": today - timedelta(days=BETWEEN_START_DAYS_AGO),
            "end": today - timedelta(days=BETWEEN_END_DAYS_AGO),
        },
        15: {"email": _author_email()},
        16: {"tag_slug": first_tag},
        17: {"category_slug": python_slug},
        21: {"first_slug": first_tag, "second_slug": second_tag},
        22: {"text": title_word},
        34: {"min_posts": SAMPLE_MIN_TAG_POSTS},
        37: {"text": _name_search_text()},
        40: {"name": SAMPLE_NEW_TAG},
        41: {"days": SAMPLE_PUBLISH_DAYS},
        42: {"category_slug": python_slug, "tag_slug": slugify(TAG_NAMES[0])},
        43: {"source_slug": testing_slug, "target_slug": career_slug},
    }


def _title_word() -> str:
    """The first word of an existing post title."""
    title = Post.objects.values_list("title", flat=True).first() or ""
    words = title.split()
    return words[0] if words else FALLBACK_WORD


def _author_email() -> str:
    """Email of a user who has published posts."""
    email = (
        User.objects.filter(posts__status=Post.Status.PUBLISHED)
        .values_list("email", flat=True)
        .first()
    )
    return email or FALLBACK_EMAIL


def _newest_post_month() -> tuple[int, int]:
    """Year and month of the newest post (so query 12 is not empty)."""
    created_at = Post.objects.values_list("created_at", flat=True).first() or timezone.now()
    return created_at.year, created_at.month


def _two_tags_of_one_post() -> tuple[str, str]:
    """Slugs of two tags of the same post (so query 21 is not empty)."""
    post = (
        Post.objects.annotate(tags_total=Count("tags"))
        .filter(tags_total__gte=TAGS_FOR_QUERY_21)
        .first()
    )
    slugs = list(post.tags.values_list("slug", flat=True)[:TAGS_FOR_QUERY_21]) if post else []
    if len(slugs) < TAGS_FOR_QUERY_21:
        return slugify(TAG_NAMES[0]), slugify(TAG_NAMES[1])
    return slugs[0], slugs[1]


def _name_search_text() -> str:
    """Part of an existing full name, like ``"jeffrey gom"`` for Jeffrey Gomez."""
    user = User.objects.first()
    if user is None:
        return FALLBACK_NAME_SEARCH
    last_name_start = user.last_name[:NAME_SEARCH_LAST_NAME_LETTERS]
    return f"{user.first_name} {last_name_start}".lower()


class Command(BaseCommand):
    help = "Run the ORM queries from apps/blog/queries.py and show results and SQL counts."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--number",
            type=int,
            help="Run only this query (1-50). Queries 40-44 change the data: run them only so",
        )
        parser.add_argument("--sql", action="store_true", help="Also print the SQL")

    def handle(self, *args: Any, **options: Any) -> None:
        number: int | None = options["number"]
        show_sql: bool = options["sql"]

        if number is not None and number not in QUERIES:
            raise CommandError(
                f"Query #{number} does not exist. "
                f"Use a number from {min(QUERIES)} to {max(QUERIES)}."
            )

        if number is not None:
            numbers = [number]
        else:
            numbers = [n for n in sorted(QUERIES) if n not in WRITE_QUERIES]

        arguments = build_query_arguments()
        for position, query_number in enumerate(numbers):
            if position:
                self.stdout.write("")  # empty line between queries
            self._run_query(query_number, arguments.get(query_number, {}), show_sql)

    def _run_query(self, number: int, arguments: dict[str, Any], show_sql: bool) -> None:
        function: Callable[..., Any] = QUERIES[number]

        try:
            with CaptureQueriesContext(connection) as context:
                result = function(**arguments)
                # A QuerySet is lazy: it must run INSIDE the "with" block, or 0 queries are counted.
                rows = list(result) if isinstance(result, QuerySet) else None
        except ObjectDoesNotExist as error:
            raise CommandError(
                f"Query #{number} ({function.__name__}) found no data: {error}. "
                "Try: python manage.py seed --clear"
            ) from error

        queries_count = len(context.captured_queries)
        noun = "query" if queries_count == 1 else "queries"
        self.stdout.write(f"#{number} {function.__name__} — {queries_count} SQL {noun}")

        if show_sql:
            for captured in context.captured_queries:
                self.stdout.write(captured["sql"])

        if rows is not None:
            self._write_rows(result, rows)
        elif isinstance(result, list):
            self._write_list(result)
        elif isinstance(result, dict) and any(isinstance(v, list) for v in result.values()):
            self._write_mapping(result)
        else:
            self.stdout.write(f"  {result}")

    def _write_rows(self, queryset: QuerySet[Any], rows: list[Any]) -> None:
        """Model rows: the object and the values added with annotate()."""
        annotation_names = list(queryset.query.annotations)
        for row in rows[:PREVIEW_ROWS]:
            if annotation_names:
                annotations = {name: getattr(row, name) for name in annotation_names}
                self.stdout.write(f"  {row} {annotations}")
            else:
                self.stdout.write(f"  {row}")
        self.stdout.write(f"  ({len(rows)} rows)")

    def _write_list(self, items: list[Any]) -> None:
        for item in items[:PREVIEW_ROWS]:
            self.stdout.write(f"  {item}")
        self.stdout.write(f"  ({len(items)} rows)")

    def _write_mapping(self, mapping: dict[str, list[Any]]) -> None:
        """``{name: [items]}``: the name and how many items it has."""
        for name, items in list(mapping.items())[:PREVIEW_ROWS]:
            self.stdout.write(f"  {name}: {len(items)} items")
        self.stdout.write(f"  ({len(mapping)} rows)")
