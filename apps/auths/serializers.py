from typing import Any

from rest_framework import serializers

from django.contrib.auth import password_validation

from apps.auths.models import User

EMAIL_TAKEN_ERROR = "A user with this email already exists."
INVALID_CREDENTIALS_ERROR = "Invalid email or password."


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name")
        # The client can't change these: in PATCH /users/me they are ignored.
        read_only_fields = ("id", "email")


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "password")
        extra_kwargs = {"password": {"write_only": True}}

    def validate_email(self, value: str) -> str:
        email = User.objects.normalize_email(value)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(EMAIL_TAKEN_ERROR)
        return email

    def validate_password(self, value: str) -> str:
        password_validation.validate_password(value)
        return value

    def create(self, validated_data: dict[str, Any]) -> User:
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        email = User.objects.normalize_email(attrs["email"])
        user = User.objects.filter(email=email).first()
        if user is None or not user.is_active or not user.check_password(attrs["password"]):
            raise serializers.ValidationError(INVALID_CREDENTIALS_ERROR)
        attrs["user"] = user
        return attrs
