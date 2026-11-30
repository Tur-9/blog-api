"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

ADMIN_URL = "admin/"
AUTHS_URL = "api/auths/"
BLOG_URL = "api/blog/"

urlpatterns = [
    path(ADMIN_URL, admin.site.urls),
    path(AUTHS_URL, include("apps.auths.urls")),
    path(BLOG_URL, include("apps.blog.urls")),
]
