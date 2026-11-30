"""Mixins shared by the Viewsets of all apps."""

from typing import Any

from rest_framework.serializers import BaseSerializer


class ValidationMixin:
    """Check the data or answer 400, written once."""
    
    def get_valid_serializer(
        self, serializer_class: type[BaseSerializer], *args: Any, **kwargs: Any
    ) -> BaseSerializer:
        serializer = serializer_class(*args, **kwargs)
        # Wrong data -> DRF stops here and answers 400 with serializer.errors
        serializer.is_valid(raise_exception=True)
        return serializer