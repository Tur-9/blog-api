"""Helpers shared by the seed command and the API."""

from django.utils.text import slugify

from apps.blog.models import POST_TITLE_MAX_LENGTH, Post

DEFAULT_SLUG = "post"
SLUG_SUFFIX_RESERVE = 10  # room kept in the slug for "-123" style suffixes


def slug_base(title: str) -> str:
    """The slug of the title, short enough to add a "-2" suffix later."""
    return slugify(title)[: POST_TITLE_MAX_LENGTH - SLUG_SUFFIX_RESERVE] or DEFAULT_SLUG


def unique_slug(title: str, used_slugs: set[str]) -> str:
    """Slugify the title; add ``-2``, ``-3``... if the slug is already taken."""
    base = slug_base(title)
    slug = base
    number = 1
    while slug in used_slugs:
        number += 1
        slug = f"{base}-{number}"
    used_slugs.add(slug)
    return slug


def unique_post_slug(title: str) -> str:
    """A slug that no post in the database has yet: ``my-post``, ``my-post-2``..."""
    used_slugs = set(
        Post.objects.filter(slug__startswith=slug_base(title)).values_list("slug", flat=True)
    )
    return unique_slug(title, used_slugs)
