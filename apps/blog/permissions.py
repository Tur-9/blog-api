from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.blog.models import Post


class IsAuthorOrStaffCanDelete(BasePermission):
    """Reading: everyone. Changing: only the author. Deleting: the author or staff."""

    def has_object_permission(self, request: Request, view: APIView, obj: Post) -> bool:
        if request.method in SAFE_METHODS:
            return True
        if obj.author_id == request.user.id:
            return True
        return request.method == "DELETE" and request.user.is_staff
