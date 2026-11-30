from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from django.db.models import Count, Q, QuerySet

from apps.blog.mixins import CachedListMixin, ObjectMixin
from apps.blog.models import Category, Post, Tag
from apps.blog.permissions import IsAuthorOrStaffCanDelete
from apps.blog.serializers import (
    CategorySerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from apps.blog.tasks import send_new_comment_email
from apps.mixins import ValidationMixin

POSTS_PAGE_SIZE = 10
CATEGORIES_CACHE_KEY = "categories"
TAGS_CACHE_KEY = "tags"


class PostPagination(PageNumberPagination):
    page_size = POSTS_PAGE_SIZE


class CategoryViewSet(CachedListMixin, viewsets.ViewSet):
    permission_classes = [AllowAny]
    queryset = Category.objects.order_by("name")
    serializer_class = CategorySerializer
    cache_key = CATEGORIES_CACHE_KEY


class TagViewSet(CachedListMixin, viewsets.ViewSet):
    permission_classes = [AllowAny]
    queryset = Tag.objects.order_by("name")
    serializer_class = TagSerializer
    cache_key = TAGS_CACHE_KEY


class PostViewSet(ValidationMixin, ObjectMixin, viewsets.ViewSet):
    # Only numbers: /posts/abc doesn't match the URL at all -> 404, not 500.
    lookup_value_regex = r"\d+"

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve"):
            permissions = [AllowAny]
        elif self.action == "comments" and self.request.method in SAFE_METHODS:
            permissions = [AllowAny]
        elif self.action in ("partial_update", "destroy"):
            permissions = [IsAuthenticated, IsAuthorOrStaffCanDelete]
        else:
            permissions = [IsAuthenticated]
        return [permission() for permission in permissions]

    # ------------------------------------------------------------------ querysets

    def get_post_queryset(self) -> QuerySet[Post]:
        """Everything the post serializers need, in a fixed number of queries (no N+1)."""
        return (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .annotate(comments_count=Count("comments"))
        )

    def get_visible_posts(self, request: Request) -> QuerySet[Post]:
        """Published posts + the drafts of the current user."""
        visible = Q(status=Post.Status.PUBLISHED)
        # AnonymousUser can't be used in filter(): check is_authenticated first.
        if request.user.is_authenticated:
            visible |= Q(author=request.user)
        return self.get_post_queryset().filter(visible)

    def get_post_detail_response(self, post_id: int, status_code: int) -> Response:
        """Load the post again (with tags and comments_count) as "one post"."""
        post = self.get_object_or_404(self.get_post_queryset(), post_id)
        return Response(PostDetailSerializer(post).data, status=status_code)

    # ------------------------------------------------------------------ posts

    def list(self, request: Request) -> Response:
        posts = self.get_post_queryset().filter(status=Post.Status.PUBLISHED)
        category_slug = request.query_params.get("category")
        if category_slug:
            posts = posts.filter(category__slug=category_slug)
        posts = posts.order_by("-created_at", "-id")

        paginator = PostPagination()
        page = paginator.paginate_queryset(posts, request, view=self)
        serializer = PostListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def retrieve(self, request: Request, pk: str) -> Response:
        post = self.get_object_or_404(self.get_visible_posts(request), pk)
        return Response(PostDetailSerializer(post).data, status=status.HTTP_200_OK)

    def create(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(PostWriteSerializer, data=request.data)
        post = serializer.save(author=request.user)  # the author is always the current user
        return self.get_post_detail_response(post.id, status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str) -> Response:
        post = self.get_object_or_404(self.get_visible_posts(request), pk)
        self.check_object_permissions(request, post)  # not the author -> 403
        serializer = self.get_valid_serializer(
            PostWriteSerializer, post, data=request.data, partial=True
        )
        serializer.save()
        return self.get_post_detail_response(post.id, status.HTTP_200_OK)

    def destroy(self, request: Request, pk: str) -> Response:
        post = self.get_object_or_404(self.get_visible_posts(request), pk)
        self.check_object_permissions(request, post)  # not the author and not staff -> 403
        post.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------ comments

    @action(detail=True, methods=["get", "post"], url_path="comments")
    def comments(self, request: Request, pk: str) -> Response:
        # Only published posts have comments. A draft -> 404 (even for its author).
        published = Post.objects.filter(status=Post.Status.PUBLISHED)
        post = self.get_object_or_404(published, pk)

        if request.method == "GET":
            comments = post.comments.select_related("author").order_by("created_at", "id")
            serializer = CommentSerializer(comments, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        serializer = self.get_valid_serializer(CommentSerializer, data=request.data)
        comment = serializer.save(post=post, author=request.user)
        if post.author_id != request.user.id:
            # .delay() puts the task into Redis and returns at once: 201 doesn't wait.
            send_new_comment_email.delay(comment.id)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
