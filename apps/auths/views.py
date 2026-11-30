from typing import Any

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from rest_framework import status, viewsets
from rest_framework.decorators import action 
from rest_framework.permissions import AllowAny 
from rest_framework.request import Request
from rest_framework.response import Response

from apps.auths.serializers import LoginSerializer, RegisterSerializer, UserSerializer
from apps.mixins import ValidationMixin

ACCESS_TOKEN_HEADER = "X-Access-Token"
REFRESH_TOKEN_HEADER = "X-Refresh-Token"


class UserViewSet(ValidationMixin, viewsets.ViewSet):
    
    
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def register(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(RegisterSerializer, data=request.data)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED) 
    
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def login(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(LoginSerializer, data=request.data)
        user = serializer.validated_data["user"]
        
        refresh = RefreshToken.for_user(user)
        headers = {
            ACCESS_TOKEN_HEADER: str(refresh.access_token),
            REFRESH_TOKEN_HEADER: str(refresh),
        }
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK, headers=headers)
    
    @action(detail=False, methods=["get", "patch"])
    def me(self, request: Request) -> Response:
        if request.method == "GET":
            return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)
        
        serializer = self.get_valid_serializer(
            UserSerializer, request.user, data=request.data, partial=True
        )
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)
    

class TokenRefreshHeaderView(TokenRefreshView):
    
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        response = super().post(request, *args, **kwargs)
        access_token = response.data.pop("access")
        response[ACCESS_TOKEN_HEADER] = access_token
        return response
    
