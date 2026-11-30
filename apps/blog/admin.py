from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Count, Prefetch, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _

from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import (
    AutocompleteSelectFilter,
    ChoicesDropdownFilter,
    MultipleRelatedDropdownFilter,
    RangeDateTimeFilter,
    RelatedDropdownFilter,
)
from unfold.contrib.forms.widgets import WysiwygWidget
from unfold.decorators import action, display
from unfold.sections import TableSection

from apps.blog.models import Category, Comment, Post, Tag

COMMENT_BODY_PREVIEW_LENGTH = 80
COMMENTS_INLINE_PER_PAGE = 10

POST_CHANGELIST_URL = "admin:blog_post_changelist"
COMMENT_CHANGELIST_URL = "admin:blog_comment_changelist"

# Keys for the colored status label (colors are set in ``@display(label={...})``)
STATUS_COLORS = {
    Post.Status.PUBLISHED.value: "success",  # green
    Post.Status.DRAFT.value: "warning",  # orange
}


def _redirect_back(request: HttpRequest, fallback_url_name: str) -> HttpResponseRedirect:
    """Go back to the page the action was clicked on (keeps filters), if it is safe."""
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(referer)
    return redirect(fallback_url_name)


# ---------------------------------------------------------------------- Category and Tag


class CategoryPostsSection(TableSection):
    """Expandable row: posts of the category."""

    verbose_name = _("Posts")
    height = 300
    related_name = "posts"
    fields = ["title", "status", "created_at"]


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("name", "slug", "display_posts_count")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    list_sections = [CategoryPostsSection]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Category]:
        # Count posts in the database with one query; prefetch posts for the expandable rows.
        posts = Post.objects.only("id", "category_id", "title", "status", "created_at")
        return (
            super()
            .get_queryset(request)
            .annotate(posts_count=Count("posts", distinct=True))
            .prefetch_related(Prefetch("posts", queryset=posts))
        )

    @display(description=_("Posts"), ordering="posts_count")
    def display_posts_count(self, obj: Category) -> int:
        return obj.posts_count


@admin.register(Tag)
class TagAdmin(ModelAdmin):
    list_display = ("name", "slug", "display_posts_count")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}

    def get_queryset(self, request: HttpRequest) -> QuerySet[Tag]:
        return super().get_queryset(request).annotate(posts_count=Count("posts", distinct=True))

    @display(description=_("Posts"), ordering="posts_count")
    def display_posts_count(self, obj: Tag) -> int:
        return obj.posts_count


# ---------------------------------------------------------------------- Comment


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ("display_post", "display_author", "display_body", "created_at")
    list_filter = [
        ("post", AutocompleteSelectFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    ]
    list_filter_submit = True
    search_fields = ("body", "author__email", "post__title")
    autocomplete_fields = ("post", "author")
    list_select_related = ("post", "author")  # no N+1: post and author come with the rows

    @display(description=_("Post"), ordering="post__title")
    def display_post(self, obj: Comment) -> str:
        return obj.post.title

    @display(description=_("Author"), ordering="author__email")
    def display_author(self, obj: Comment) -> str:
        return obj.author.email

    @display(description=_("Comment"))
    def display_body(self, obj: Comment) -> str:
        return Truncator(obj.body).chars(COMMENT_BODY_PREVIEW_LENGTH)


# ---------------------------------------------------------------------- Post


class PostCommentsSection(TableSection):
    """Expandable row: comments of the post."""

    verbose_name = _("Comments")
    height = 300
    related_name = "comments"
    fields = ["author_email", "body_preview", "created_at"]

    @display(description=_("Author"))
    def author_email(self, instance: Comment) -> str:
        return instance.author.email  # author is loaded with select_related

    @display(description=_("Comment"))
    def body_preview(self, instance: Comment) -> str:
        return Truncator(instance.body).chars(COMMENT_BODY_PREVIEW_LENGTH)


class CommentInline(TabularInline):
    """Comments on the post page: own tab, 10 per page."""

    model = Comment
    tab = True
    per_page = COMMENTS_INLINE_PER_PAGE
    extra = 0
    fields = ("display_author", "body", "created_at")
    readonly_fields = ("display_author", "created_at")
    show_change_link = True

    def get_queryset(self, request: HttpRequest) -> QuerySet[Comment]:
        return super().get_queryset(request).select_related("author")

    def has_add_permission(self, request: HttpRequest, obj: Post | None = None) -> bool:
        return False  # a comment needs an author: add comments in the Comments section

    @display(description=_("Author"))
    def display_author(self, obj: Comment) -> str:
        return obj.author.email


@admin.register(Post)
class PostAdmin(ModelAdmin):
    # ---- list page
    list_display = (
        "display_header",
        "display_status",
        "category",
        "display_tags",
        "display_comments_count",
        "created_at",
    )
    list_filter = [
        ("status", ChoicesDropdownFilter),
        ("category", RelatedDropdownFilter),
        ("tags", MultipleRelatedDropdownFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    ]
    list_filter_submit = True
    search_fields = ("title", "body", "author__email")
    list_select_related = ("author", "category")
    list_sections = [PostCommentsSection]

    # ---- actions
    actions = ["publish_selected", "move_to_drafts"]  # bulk, with checkboxes
    actions_row = ["toggle_publish"]  # button in every row
    actions_list = ["publish_all_drafts"]  # button above the list
    actions_detail = ["open_comments"]  # button on the post page
    actions_submit_line = ["save_and_publish"]  # next to the "Save" button

    # ---- edit page
    fieldsets = (
        (_("Content"), {"classes": ["tab"], "fields": ("title", "slug", "body")}),
        (_("Classification"), {"classes": ["tab"], "fields": ("category", "tags", "status")}),
        (_("Meta"), {"classes": ["tab"], "fields": ("author", "created_at", "updated_at")}),
    )
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("author", "category", "tags")
    readonly_fields = ("created_at", "updated_at")
    formfield_overrides = {models.TextField: {"widget": WysiwygWidget}}
    warn_unsaved_form = True
    inlines = [CommentInline]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Post]:
        comments = Comment.objects.select_related("author")
        return (
            super()
            .get_queryset(request)
            .annotate(comments_count=Count("comments", distinct=True))
            .prefetch_related("tags", Prefetch("comments", queryset=comments))
        )

    # ---- list columns

    @display(description=_("Post"), header=True)
    def display_header(self, obj: Post) -> list[str]:
        # [title, subtitle, text inside the circle]
        author = obj.author
        return [obj.title, author.get_full_name() or author.email, author.get_initials()]

    @display(
        description=_("Status"),
        ordering="status",
        label=STATUS_COLORS,
    )
    def display_status(self, obj: Post) -> tuple[str, str]:
        return obj.status, obj.get_status_display()  # (key for the color, text to show)

    @display(description=_("Tags"), dropdown=True)
    def display_tags(self, obj: Post) -> dict[str, object]:
        # tags are prefetched: use .all() and len(), not .count() (which makes a query per row)
        tags = obj.tags.all()
        return {
            "title": f"{len(tags)}",
            "items": [{"title": tag.name} for tag in tags],
        }

    @display(description=_("Comments"), ordering="comments_count")
    def display_comments_count(self, obj: Post) -> int:
        return obj.comments_count

    # ---- bulk actions

    @action(description=_("Publish selected"), permissions=["change"])
    def publish_selected(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        post_ids = list(queryset.values_list("pk", flat=True))
        updated = self._set_status(post_ids, Post.Status.PUBLISHED)
        self.message_user(request, f"Published posts: {updated}.", messages.SUCCESS)

    @action(description=_("Move to drafts"), permissions=["change"])
    def move_to_drafts(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        post_ids = list(queryset.values_list("pk", flat=True))
        updated = self._set_status(post_ids, Post.Status.DRAFT)
        self.message_user(request, f"Moved to drafts: {updated}.", messages.SUCCESS)

    # ---- row / list / detail / submit-line actions

    @action(description=_("Publish / unpublish"), url_path="toggle-publish")
    def toggle_publish(self, request: HttpRequest, object_id: int) -> HttpResponse:
        self._require_change_permission(request)
        post = get_object_or_404(Post, pk=object_id)
        new_status = (
            Post.Status.DRAFT if post.status == Post.Status.PUBLISHED else Post.Status.PUBLISHED
        )
        self._set_status([post.pk], new_status)
        self.message_user(request, f"“{post.title}” is now {new_status.label.lower()}.")
        return _redirect_back(request, POST_CHANGELIST_URL)

    @action(description=_("Publish all drafts"), url_path="publish-all-drafts")
    def publish_all_drafts(self, request: HttpRequest) -> HttpResponse:
        self._require_change_permission(request)
        draft_ids = list(
            Post.objects.filter(status=Post.Status.DRAFT).values_list("pk", flat=True)
        )
        updated = self._set_status(draft_ids, Post.Status.PUBLISHED)
        self.message_user(request, f"Published drafts: {updated}.", messages.SUCCESS)
        return redirect(POST_CHANGELIST_URL)

    @action(description=_("Open comments"), url_path="open-comments")
    def open_comments(self, request: HttpRequest, object_id: int) -> HttpResponse:
        return redirect(f"{reverse(COMMENT_CHANGELIST_URL)}?post__id__exact={object_id}")

    @action(description=_("Save & publish"))
    def save_and_publish(self, request: HttpRequest, obj: Post) -> None:
        # Runs after the object has been saved.
        self._set_status([obj.pk], Post.Status.PUBLISHED)
        self.message_user(request, f"“{obj.title}” is published.", messages.SUCCESS)

    # ---- helpers

    @staticmethod
    def _set_status(post_ids: list[int], status: str) -> int:
        # .update() skips auto_now, so updated_at is set by hand.
        return Post.objects.filter(pk__in=post_ids).update(
            status=status, updated_at=timezone.now()
        )

    def _require_change_permission(self, request: HttpRequest) -> None:
        if not self.has_change_permission(request):
            raise PermissionDenied
