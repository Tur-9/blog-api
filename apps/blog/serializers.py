from typing import Any

from rest_framework import serializers

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.utils import unique_post_slug


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "first_name", "last_name")


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class PostListSerializer(serializers.ModelSerializer):
    """A post in the list: author, category and tags are objects, not ids."""

    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)  # no category -> null
    tags = TagSerializer(many=True, read_only=True)
    # Not a model field: it comes from annotate(comments_count=Count("comments")).
    comments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "comments_count",
            "created_at",
        )


class PostDetailSerializer(PostListSerializer):
    """One post: the same fields + body and updated_at."""

    class Meta(PostListSerializer.Meta):
        fields = (*PostListSerializer.Meta.fields, "body", "updated_at")


class PostWriteSerializer(serializers.ModelSerializer):
    """Input for POST and PATCH: the client sends ids of the category and the tags."""

    class Meta:
        model = Post
        fields = ("title", "body", "category", "tags", "status")

    def create(self, validated_data: dict[str, Any]) -> Post:
        # The client doesn't send the slug: we make it from the title.
        validated_data["slug"] = unique_post_slug(validated_data["title"])
        return super().create(validated_data)


class CommentSerializer(serializers.ModelSerializer):
    """The client sends only body. author and created_at are set by the server."""

    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "author", "body", "created_at")
        read_only_fields = ("id", "created_at")
