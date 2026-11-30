from rest_framework.routers import DefaultRouter

from django.urls import include, path

from apps.blog.views import CategoryViewSet, PostViewSet, TagViewSet

app_name = "blog"

router = DefaultRouter(trailing_slash=False)
router.register("categories", CategoryViewSet, basename="categories")
router.register("tags", TagViewSet, basename="tags")
router.register("posts", PostViewSet, basename="posts")

urlpatterns = [
    path("v1/", include(router.urls)),
]
