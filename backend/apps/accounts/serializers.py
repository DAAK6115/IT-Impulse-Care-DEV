from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .utils import normalize_identifier


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    is_admin = serializers.BooleanField(source="is_platform_admin", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "phone", "first_name", "last_name", "full_name",
            "role", "is_admin", "whatsapp_opt_in", "date_joined",
        ]
        read_only_fields = ["id", "email", "phone", "role", "is_admin", "date_joined"]


class OTPRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(help_text="E-mail ou numéro de téléphone (+225…)")

    def validate_identifier(self, value):
        ident, kind = normalize_identifier(value)
        if not kind:
            raise serializers.ValidationError("E-mail ou téléphone invalide.")
        self.context["kind"] = kind
        return ident


class OTPSentSerializer(serializers.Serializer):
    detail = serializers.CharField()
    expires_at = serializers.DateTimeField()
    debug_code = serializers.CharField(required=False, help_text="Présent seulement en développement (OTP_DEBUG_ECHO)")


class OTPVerifySerializer(OTPRequestSerializer):
    code = serializers.CharField(min_length=6, max_length=6)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)


class AdminLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(email=attrs["email"].lower(), password=attrs["password"])
        if not user or not user.is_platform_admin:
            raise serializers.ValidationError("Identifiants invalides.")
        attrs["user"] = user
        return attrs


class TokenResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()
    created = serializers.BooleanField(required=False)


class AdminUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = ["id", "email", "phone", "first_name", "last_name", "role", "is_active", "password", "date_joined"]
        read_only_fields = ["id", "date_joined"]

    def create(self, validated):
        password = validated.pop("password", None)
        user = User.objects.create_user(password=password, **validated)
        if user.is_platform_admin:
            user.is_staff = True
            user.save(update_fields=["is_staff"])
        return user

    def update(self, instance, validated):
        password = validated.pop("password", None)
        for k, v in validated.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
        instance.is_staff = instance.is_platform_admin
        instance.save()
        return instance
