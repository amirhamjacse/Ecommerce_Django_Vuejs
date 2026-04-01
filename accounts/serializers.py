from django.contrib.auth import authenticate
from django.utils.text import slugify
from uuid import uuid4
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User


class UserSerializer(serializers.ModelSerializer):
    role_names = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "is_staff",
            "is_active",
            "date_joined",
            "role_names",
        ]
        read_only_fields = ["id", "is_staff", "is_active", "date_joined", "role_names"]

    def get_role_names(self, obj):
        return list(obj.roles.filter(is_active=True).values_list("name", flat=True))


class SignupSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=["customer", "admin"], default="customer")

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value.lower()

    def create(self, validated_data):
        name = validated_data["name"].strip()

        base_username = slugify(name).replace("-", "_")[:120] or "user"
        username = base_username
        while User.objects.filter(username=username).exists():
            username = f"{base_username}_{uuid4().hex[:6]}"

        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            username=username,
        )

        # Requesting admin role from public signup should not grant staff privileges.
        if validated_data.get("role") == "admin":
            user.is_staff = False
            user.save(update_fields=["is_staff"])

        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email", "").lower()
        password = attrs.get("password")

        user = authenticate(request=self.context.get("request"), email=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email or password.")

        if not user.is_active:
            raise serializers.ValidationError("This account is inactive.")

        refresh = RefreshToken.for_user(user)

        attrs["user"] = user
        attrs["refresh"] = str(refresh)
        attrs["access"] = str(refresh.access_token)
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            token = RefreshToken(value)
            token.blacklist()
        except Exception as exc:
            raise serializers.ValidationError("Invalid refresh token.") from exc
        return value


class MeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["username"]
