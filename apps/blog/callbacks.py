"""Callbacks used by the ``UNFOLD`` setting (referenced there as dotted-path strings)."""
import json
from typing import Any

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import HttpRequest
from django.utils.translation import gettext as _

from apps.blog.models import Category, Comment, Post
from settings import conf

ENVIRONMENT_LABELS = {
    conf.ENV_LOCAL: ("Local", "warning"),  # orange badge
    conf.ENV_PROD: ("Production", "danger"),  # red badge
}

TOP_AUTHORS_LIMIT = 5
PERCENT = 100
CHART_COLOR = "#2563eb"  # Tailwind blue-600, matches the primary palette
CHART_BORDER_RADIUS = 4
UNCATEGORIZED_LABEL = "No category"


def environment_callback(request: HttpRequest) -> list[str]:
    """Badge in the admin header: ``Local`` (orange) or ``Production`` (red)."""
    label, color = ENVIRONMENT_LABELS.get(conf.ENV_ID, (conf.ENV_ID.title(), "info"))
    return [label, color]


def drafts_badge(request: HttpRequest) -> int:
    """Number of drafts, shown as a badge next to "Posts" in the sidebar (0 hides the badge)."""
    return Post.objects.filter(status=Post.Status.DRAFT).count()


def is_superuser(request: HttpRequest) -> bool:
    """Used to show the "Users & Access" sidebar section only to superusers."""
    return request.user.is_superuser


def dashboard_callback(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    """Add the data for ``templates/admin/index.html`` to the template context."""
    user_model = get_user_model()

    # One query for both numbers instead of two .count() calls.
    post_stats = Post.objects.aggregate(
        published=Count("id", filter=Q(status=Post.Status.PUBLISHED)),
        drafts=Count("id", filter=Q(status=Post.Status.DRAFT)),
    )
    published: int = post_stats["published"]
    drafts: int = post_stats["drafts"]
    total_posts = published + drafts

    context.update(
        {
            "cards": [
                {"title": _("Users"), "value": user_model.objects.count()},
                {"title": _("Published posts"), "value": published},
                {"title": _("Drafts"), "value": drafts},
                {"title": _("Comments"), "value": Comment.objects.count()},
            ],
            "posts_by_category_chart": _posts_by_category_chart(),
            "top_authors_table": _top_authors_table(),
            "progress_bars": [
                _progress_bar(_("Published"), published, total_posts),
                _progress_bar(_("Drafts"), drafts, total_posts),
            ],
        }
    )
    return context


def _progress_bar(title: str, part: int, total: int) -> dict[str, Any]:
    """Data for the Unfold progress component: share of ``part`` in ``total`` posts."""
    return {
        "title": title,
        "description": f"{part} / {total}",
        "value": round(part / total * PERCENT) if total else 0,
    }


def _posts_by_category_chart() -> str:
    """Bar chart data in Chart.js format (a JSON string)."""
    rows = list(
        Category.objects.annotate(posts_count=Count("posts")).order_by("-posts_count", "name")
    )
    labels = [category.name for category in rows]
    values = [category.posts_count for category in rows]

    uncategorized = Post.objects.filter(category__isnull=True).count()
    if uncategorized:
        labels.append(_(UNCATEGORIZED_LABEL))
        values.append(uncategorized)

    return json.dumps(
        {
            "labels": labels,
            "datasets": [
                {
                    "label": _("Posts"),
                    "data": values,
                    "backgroundColor": CHART_COLOR,
                    "borderRadius": CHART_BORDER_RADIUS,
                }
            ],
        }
    )


def _top_authors_table() -> dict[str, list[Any]]:
    """Top authors by number of posts, in the format of the Unfold table component."""
    authors = (
        get_user_model()
        .objects.annotate(posts_count=Count("posts"))
        .filter(posts_count__gt=0)
        .order_by("-posts_count", "email")[:TOP_AUTHORS_LIMIT]
    )
    return {
        "headers": ["#", _("Author"), _("Email"), _("Posts")],
        "rows": [
            [position, author.get_full_name(), author.email, author.posts_count]
            for position, author in enumerate(authors, start=1)
        ],
    }
