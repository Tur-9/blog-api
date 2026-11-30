from rest_framework.routers import DefaultRouter

from django.urls import include, path

from apps.auths.views import TokenRefreshHeaderView, UserViewSet

app_name = "auths"

router = DefaultRouter(trailing_slash=False)
router.register("users", UserViewSet, basename="users")

urlpatterns: list = [
    path("v1/", include(router.urls)),
    path("v1/token/refresh", TokenRefreshHeaderView.as_view(), name="token-refresh"),
]
