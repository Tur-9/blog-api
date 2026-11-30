"""50 ORM queries for the blog (Homework 3).

Run them with ``python manage.py queries`` (see the ``queries`` management command).
The database does the work: filtering, sorting, counting. No raw SQL.
"""
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    Exists,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce, Concat, TruncMonth
from django.utils import timezone
from django.utils.text import slugify

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag

PUBLISHED = Post.Status.PUBLISHED
DRAFT = Post.Status.DRAFT

NEWEST_POSTS_LIMIT = 5
PAGE_SIZE = 10
UNCATEGORIZED = "Uncategorized"
EDIT_DELAY = timedelta(hours=1)
AVERAGE_DIGITS = 2
TOP_AUTHORS_LIMIT = 5
FEED_LIMIT = 50
NEWEST_WITH_TAGS_LIMIT = 20

HOT_COMMENTS = 10  # 10 comments or more
NORMAL_COMMENTS = 3  # 3 comments or more
POPULARITY_HOT = "hot"
POPULARITY_NORMAL = "normal"
POPULARITY_QUIET = "quiet"

PAGE_ERROR = "page must be 1 or greater"
SAME_CATEGORY_ERROR = "source and target categories must be different"


# ---------------------------------------------------------------------- Level 1: first queries


def categories_by_name() -> QuerySet[Category]:
    """1. All categories, sorted by name A -> Z."""
    return Category.objects.order_by("name")


def published_posts() -> QuerySet[Post]:
    """2. Published posts, newest first."""
    return Post.objects.filter(status=PUBLISHED).order_by("-created_at")


def newest_published_posts() -> QuerySet[Post]:
    """3. The 5 newest published posts."""
    return published_posts()[:NEWEST_POSTS_LIMIT]


def post_by_slug(slug: str) -> Post | None:
    """4. The post with this slug, or None (first() does not raise an exception)."""
    return Post.objects.filter(slug=slug).first()


def active_users_count() -> int:
    """5. Number of active users (staff users are not counted)."""
    return User.objects.filter(is_active=True, is_staff=False).count()


def has_drafts() -> bool:
    """6. True if there is at least one draft (exists() is cheaper than count())."""
    return Post.objects.filter(status=DRAFT).exists()


def published_posts_page(page: int) -> QuerySet[Post]:
    """7. One page of published posts, newest first (10 per page, pages start at 1)."""
    if page < 1:
        raise ValueError(PAGE_ERROR)
    start = (page - 1) * PAGE_SIZE
    return published_posts()[start : start + PAGE_SIZE]


# ---------------------------------------------------------------------- Level 2: field lookups


def posts_with_word_in_title(word: str) -> QuerySet[Post]:
    """8. Posts whose title contains the word (letter case does not matter)."""
    return Post.objects.filter(title__icontains=word)


def users_with_email_domain(domain: str) -> QuerySet[User]:
    """9. Users whose email ends with ``@domain``."""
    return User.objects.filter(email__iendswith=f"@{domain}")


def posts_without_category() -> QuerySet[Post]:
    """10. Posts that have no category."""
    return Post.objects.filter(category__isnull=True)


def categories_by_slugs(slugs: list[str]) -> QuerySet[Category]:
    """11. Categories whose slug is in the list."""
    return Category.objects.filter(slug__in=slugs)


def posts_in_month(year: int, month: int) -> QuerySet[Post]:
    """12. Posts created in this month of this year."""
    return Post.objects.filter(created_at__year=year, created_at__month=month)


def posts_last_days(days: int) -> QuerySet[Post]:
    """13. Posts created in the last ``days`` days."""
    return Post.objects.filter(created_at__gte=timezone.now() - timedelta(days=days))


def posts_between(start: date, end: date) -> QuerySet[Post]:
    """14. Posts created from ``start`` to ``end``, both days included.

    created_at__range would turn ``end`` into midnight at the START of that day,
    so the posts written later that day would be lost. ``created_at__date`` compares days.
    """
    return Post.objects.filter(created_at__date__range=(start, end))


# ---------------------------------------------------------------------- Level 3: relations


def author_published_posts(email: str) -> QuerySet[Post]:
    """15. Published posts of the author with this email (letter case does not matter)."""
    return Post.objects.filter(author__email__iexact=email, status=PUBLISHED)


def posts_with_tag(tag_slug: str) -> QuerySet[Post]:
    """16. Posts that have the tag with this slug."""
    return Post.objects.filter(tags__slug=tag_slug)


def comments_in_category(category_slug: str) -> QuerySet[Comment]:
    """17. Comments on posts of the category with this slug."""
    return Comment.objects.filter(post__category__slug=category_slug)


def users_with_published_posts() -> QuerySet[User]:
    """18. Users with at least one published post, each user once.

    The JOIN repeats a user once per post, so distinct() is needed.
    """
    return User.objects.filter(posts__status=PUBLISHED).distinct()


def posts_without_tags() -> QuerySet[Post]:
    """19. Posts that have no tags."""
    return Post.objects.filter(tags__isnull=True)


def users_without_comments() -> QuerySet[User]:
    """20. Users who have never written a comment."""
    return User.objects.filter(comments__isnull=True)


def posts_with_both_tags(first_slug: str, second_slug: str) -> QuerySet[Post]:
    """21. Posts that have BOTH tags.

    Two filter() calls make two JOINs, so each tag is checked on its own.
    One filter() with ``tags__slug__in`` would mean "one tag OR the other".
    """
    return Post.objects.filter(tags__slug=first_slug).filter(tags__slug=second_slug)


# ---------------------------------------------------------------------- Level 4: Q and F


def search_posts(text: str) -> QuerySet[Post]:
    """22. Posts with the text in the title OR in the body (letter case does not matter)."""
    return Post.objects.filter(Q(title__icontains=text) | Q(body__icontains=text))


def published_posts_missing_info() -> QuerySet[Post]:
    """23. Published posts without a category OR without tags, each post once."""
    return (
        Post.objects.filter(status=PUBLISHED)
        .filter(Q(category__isnull=True) | Q(tags__isnull=True))
        .distinct()
    )


def edited_posts() -> QuerySet[Post]:
    """24. Posts edited more than 1 hour after they were created."""
    return Post.objects.filter(updated_at__gt=F("created_at") + EDIT_DELAY)


def comments_by_post_author() -> QuerySet[Comment]:
    """25. Comments that the author of a post wrote under their own post."""
    return Comment.objects.filter(author=F("post__author"))


def comments_before_post() -> QuerySet[Comment]:
    """26. Comments created before their post (must be empty)."""
    return Comment.objects.filter(created_at__lt=F("post__created_at"))


# ---------------------------------------------------------------------- Level 5: values


def published_authors_emails() -> list[str]:
    """27. Unique emails of authors with published posts, sorted A -> Z."""
    return list(
        User.objects.filter(posts__status=PUBLISHED)
        .values_list("email", flat=True)
        .distinct()
        .order_by("email")
    )


def published_posts_overview() -> list[dict[str, Any]]:
    """28. One dict per published post: title, author_email, category_name."""
    return list(
        Post.objects.filter(status=PUBLISHED).values(
            "title",
            author_email=F("author__email"),
            category_name=Coalesce("category__name", Value(UNCATEGORIZED)),
        )
    )


# ---------------------------------------------------------------------- Level 6: aggregate


def posts_stats() -> dict[str, Any]:
    """29. Post counts and first / last post dates, in one SQL query."""
    return Post.objects.aggregate(
        total=Count("id"),
        published=Count("id", filter=Q(status=PUBLISHED)),
        drafts=Count("id", filter=Q(status=DRAFT)),
        first_post_at=Min("created_at"),
        last_post_at=Max("created_at"),
    )


def average_comments_per_post() -> float:
    """30. Average number of comments on a published post (posts with 0 comments count too).

    Step 1 (annotate): count the comments of every post.
    Step 2 (aggregate): average those numbers. Both steps run in one SQL query.
    """
    result = (
        Post.objects.filter(status=PUBLISHED)
        .annotate(comment_count=Count("comments"))
        .aggregate(average=Avg("comment_count", default=0.0))
    )
    return round(result["average"], AVERAGE_DIGITS)


# ---------------------------------------------------------------------- Level 7: annotate


def categories_with_post_count() -> QuerySet[Category]:
    """31. Every category with ``post_count``; most posts first, then by name."""
    return Category.objects.annotate(post_count=Count("posts")).order_by("-post_count", "name")


def categories_with_published_count() -> QuerySet[Category]:
    """32. Every category with ``published_count``; categories with 0 are kept.

    The condition is inside Count(filter=...): filter() before annotate() would drop them.
    """
    return Category.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=PUBLISHED))
    )


def top_authors() -> QuerySet[User]:
    """33. Top 5 users by number of published posts, with ``published_count``."""
    return (
        User.objects.annotate(published_count=Count("posts", filter=Q(posts__status=PUBLISHED)))
        .filter(published_count__gt=0)
        .order_by("-published_count", "email")[:TOP_AUTHORS_LIMIT]
    )


def popular_tags(min_posts: int) -> QuerySet[Tag]:
    """34. Tags used in at least ``min_posts`` posts, with ``post_count``."""
    return (
        Tag.objects.annotate(post_count=Count("posts"))
        .filter(post_count__gte=min_posts)  # after annotate(): this is HAVING
        .order_by("-post_count", "name")
    )


def posts_per_status() -> list[dict[str, Any]]:
    """35. Number of posts for each status."""
    return list(
        Post.objects.values("status").annotate(count=Count("id")).order_by("status")
    )


def users_activity() -> QuerySet[User]:
    """36. Every user with ``post_count`` and ``comment_count``.

    Two Count() over two "many" relations multiply each other (4 posts x 26 comments = 104),
    so both use distinct=True.
    """
    return User.objects.annotate(
        post_count=Count("posts", distinct=True),
        comment_count=Count("comments", distinct=True),
    ).order_by("email")


# ---------------------------------------------------------------------- Level 8: functions


def search_users_by_full_name(text: str) -> QuerySet[User]:
    """37. Users whose full name ("First Last") contains the text (letter case ignored)."""
    return User.objects.annotate(
        full_name=Concat("first_name", Value(" "), "last_name")
    ).filter(full_name__icontains=text)


def published_posts_per_month() -> list[dict[str, Any]]:
    """38. Number of published posts in each month, oldest month first."""
    return list(
        Post.objects.filter(status=PUBLISHED)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )


def posts_with_popularity() -> QuerySet[Post]:
    """39. Every post with ``comment_count`` and ``popularity`` (hot / normal / quiet)."""
    return Post.objects.annotate(comment_count=Count("comments")).annotate(
        popularity=Case(
            When(comment_count__gte=HOT_COMMENTS, then=Value(POPULARITY_HOT)),
            When(comment_count__gte=NORMAL_COMMENTS, then=Value(POPULARITY_NORMAL)),
            default=Value(POPULARITY_QUIET),
            output_field=CharField(),
        )
    )


# ---------------------------------------------------------------------- Level 9: changing data


def get_or_create_tag(name: str) -> tuple[Tag, bool]:
    """40. The tag with this name; it is created if it does not exist.

    We search by slug: "Django ORM" and "django orm" give the same (unique) slug.
    """
    return Tag.objects.get_or_create(slug=slugify(name), defaults={"name": name})


def publish_old_drafts(days: int) -> int:
    """41. Publish drafts older than ``days`` days with one SQL query; return how many."""
    # update() does not call save(), so auto_now does not work: updated_at is set by hand.
    return Post.objects.filter(
        status=DRAFT, created_at__lt=timezone.now() - timedelta(days=days)
    ).update(status=PUBLISHED, updated_at=timezone.now())


def tag_category_posts(category_slug: str, tag_slug: str) -> int:
    """42. Add the tag to every post of the category; return the number of those posts."""
    tag = Tag.objects.get(slug=tag_slug)
    post_ids = list(
        Post.objects.filter(category__slug=category_slug).values_list("pk", flat=True)
    )
    tag.posts.add(*post_ids)  # add() skips the posts that already have this tag
    return len(post_ids)


def merge_categories(source_slug: str, target_slug: str) -> int:
    """43. Move all posts of the source category to the target one, then delete the source."""
    if source_slug == target_slug:
        raise ValueError(SAME_CATEGORY_ERROR)
    with transaction.atomic():
        source = Category.objects.get(slug=source_slug)
        target = Category.objects.get(slug=target_slug)
        # Move the posts first: Post.category is SET_NULL, so deleting the source first
        # would leave its posts without a category.
        moved = Post.objects.filter(category=source).update(category=target)
        source.delete()
    return moved


def delete_inactive_users_comments() -> int:
    """44. Delete all comments written by inactive users; return how many were deleted."""
    _, deleted_per_model = Comment.objects.filter(author__is_active=False).delete()
    return deleted_per_model.get(Comment._meta.label, 0)


# ---------------------------------------------------------------------- Level 10: N+1


def published_feed() -> list[str]:
    """45. The 50 newest published posts as ``title | author email | category``. 1 SQL query."""
    posts = published_posts().select_related("author", "category")[:FEED_LIMIT]
    return [
        f"{post.title} | {post.author.email} | "
        f"{post.category.name if post.category else UNCATEGORIZED}"
        for post in posts
    ]


def newest_posts_with_tags() -> list[str]:
    """46. The 20 newest posts as ``title: tag1, tag2``. 2 SQL queries."""
    posts = Post.objects.prefetch_related("tags").order_by("-created_at")[:NEWEST_WITH_TAGS_LIMIT]
    # post.tags.all() uses the prefetched data (post.tags.filter() would make a new query).
    return [f"{post.title}: {', '.join(tag.name for tag in post.tags.all())}" for post in posts]


def categories_with_published_posts() -> dict[str, list[str]]:
    """47. ``{category name: [titles of its published posts, newest first]}``. 2 SQL queries."""
    categories = Category.objects.prefetch_related(
        # The filter is INSIDE the prefetch, so the drafts are never loaded.
        Prefetch("posts", queryset=published_posts(), to_attr="published_posts")
    )
    return {
        category.name: [post.title for post in category.published_posts]
        for category in categories
    }


# ---------------------------------------------------------------------- Level 11: Subquery


def posts_with_last_comment() -> QuerySet[Post]:
    """48. Published posts with ``last_comment``: the body of the newest comment (or None)."""
    newest_comment = (
        Comment.objects.filter(post=OuterRef("pk"))
        .order_by("-created_at", "-pk")
        .values("body")[:1]
    )
    return published_posts().annotate(last_comment=Subquery(newest_comment))


def posts_with_staff_comments() -> QuerySet[Post]:
    """49. Posts with at least one comment from a staff user (Exists: no distinct needed)."""
    staff_comments = Comment.objects.filter(post=OuterRef("pk"), author__is_staff=True)
    return Post.objects.filter(Exists(staff_comments))


def users_with_draft_as_latest_post() -> QuerySet[User]:
    """50. Users whose newest post is a draft, with ``latest_post_status``."""
    latest_post = (
        Post.objects.filter(author=OuterRef("pk"))
        .order_by("-created_at", "-pk")
        .values("status")[:1]
    )
    return User.objects.annotate(latest_post_status=Subquery(latest_post)).filter(
        latest_post_status=DRAFT
    )


# number -> function (used by ``python manage.py queries``)
QUERIES: dict[int, Callable[..., Any]] = {
    1: categories_by_name,
    2: published_posts,
    3: newest_published_posts,
    4: post_by_slug,
    5: active_users_count,
    6: has_drafts,
    7: published_posts_page,
    8: posts_with_word_in_title,
    9: users_with_email_domain,
    10: posts_without_category,
    11: categories_by_slugs,
    12: posts_in_month,
    13: posts_last_days,
    14: posts_between,
    15: author_published_posts,
    16: posts_with_tag,
    17: comments_in_category,
    18: users_with_published_posts,
    19: posts_without_tags,
    20: users_without_comments,
    21: posts_with_both_tags,
    22: search_posts,
    23: published_posts_missing_info,
    24: edited_posts,
    25: comments_by_post_author,
    26: comments_before_post,
    27: published_authors_emails,
    28: published_posts_overview,
    29: posts_stats,
    30: average_comments_per_post,
    31: categories_with_post_count,
    32: categories_with_published_count,
    33: top_authors,
    34: popular_tags,
    35: posts_per_status,
    36: users_activity,
    37: search_users_by_full_name,
    38: published_posts_per_month,
    39: posts_with_popularity,
    40: get_or_create_tag,
    41: publish_old_drafts,
    42: tag_category_posts,
    43: merge_categories,
    44: delete_inactive_users_comments,
    45: published_feed,
    46: newest_posts_with_tags,
    47: categories_with_published_posts,
    48: posts_with_last_comment,
    49: posts_with_staff_comments,
    50: users_with_draft_as_latest_post,
}
