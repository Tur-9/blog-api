from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from django.core.cache import cache
from django.db.models import Model, QuerySet
from django.shortcuts import get_object_or_404

CACHE_TIMEOUT = 60 * 10  # 10 minutes, in seconds


class CachedListMixin:
    """list() that looks in the Redis cache first. Used by categories and tags."""

    cache_key: str
    queryset: QuerySet
    serializer_class: type[BaseSerializer]

    def list(self, request: Request) -> Response:
        data = cache.get(self.cache_key)
        if data is None:  # not in the cache: read the database and put the answer there
            data = self.serializer_class(self.queryset.all(), many=True).data
            cache.set(self.cache_key, data, CACHE_TIMEOUT)
        return Response(data, status=status.HTTP_200_OK)


class ObjectMixin:
    """ "Find the object or answer 404", written once."""

    def get_object_or_404(self, queryset: QuerySet, pk: str) -> Model:
        return get_object_or_404(queryset, pk=pk)
