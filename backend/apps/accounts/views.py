from django.conf import settings
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import log_action
from apps.notifications.services import send_otp

from .models import OTPCode, User
from .permissions import IsSuperAdmin
from .serializers import (
    AdminLoginSerializer, AdminUserSerializer, OTPRequestSerializer, OTPSentSerializer,
    OTPVerifySerializer, TokenResponseSerializer, UserSerializer, tokens_for,
)


class OTPRequestView(APIView):
    """Étape 1 de la connexion contributeur : envoi d'un code à 6 chiffres."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_request"

    @extend_schema(request=OTPRequestSerializer, responses=OTPSentSerializer, tags=["Authentification"])
    def post(self, request):
        ser = OTPRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        identifier = ser.validated_data["identifier"]
        otp, code = OTPCode.issue(identifier)
        send_otp(identifier, ser.context["kind"], code)
        data = {"detail": "Code envoyé.", "expires_at": otp.expires_at}
        if settings.OTP_DEBUG_ECHO:
            data["debug_code"] = code  # uniquement en développement
        return Response(data)


class OTPVerifyView(APIView):
    """Étape 2 : vérification du code, création du compte si besoin, renvoi des jetons JWT.

    Les contributions passées faites avec le même e-mail/téléphone sont rattachées au compte.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_verify"

    @extend_schema(request=OTPVerifySerializer, responses=TokenResponseSerializer, tags=["Authentification"])
    def post(self, request):
        ser = OTPVerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        identifier = ser.validated_data["identifier"]
        kind = ser.context["kind"]
        otp = OTPCode.objects.filter(identifier=identifier, used_at__isnull=True).first()
        if not otp or not otp.verify(ser.validated_data["code"]):
            return Response({"detail": "Code invalide ou expiré."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            lookup = {kind: identifier}
            user, created = User.objects.get_or_create(**lookup)
            changed = False
            for field in ("first_name", "last_name"):
                val = ser.validated_data.get(field)
                if val and not getattr(user, field):
                    setattr(user, field, val)
                    changed = True
            if created:
                user.set_unusable_password()
                changed = True
            if changed:
                user.save()
            from apps.contributions.services import attach_contributions_to_user
            attach_contributions_to_user(user)

        return Response({**tokens_for(user), "user": UserSerializer(user).data, "created": created})


class AdminLoginView(APIView):
    """Connexion administrateur par e-mail + mot de passe."""

    permission_classes = [AllowAny]

    @extend_schema(request=AdminLoginSerializer, responses=TokenResponseSerializer, tags=["Authentification"])
    def post(self, request):
        ser = AdminLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.validated_data["user"]
        log_action(user, "admin.login", user, request=request)
        return Response({**tokens_for(user), "user": UserSerializer(user).data})


@extend_schema(tags=["Espace personnel"])
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["Admin - Utilisateurs"])
class AdminUserViewSet(viewsets.ModelViewSet):
    """Gestion des comptes administrateurs (super administrateur uniquement)."""

    serializer_class = AdminUserSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["role", "is_active"]
    search_fields = ["email", "first_name", "last_name", "phone"]

    def get_queryset(self):
        return User.objects.all()

    def perform_create(self, serializer):
        user = serializer.save()
        log_action(self.request.user, "user.create", user, {"role": user.role}, request=self.request)

    def perform_update(self, serializer):
        user = serializer.save()
        log_action(self.request.user, "user.update", user, {"role": user.role}, request=self.request)

    def perform_destroy(self, instance):
        log_action(self.request.user, "user.deactivate", instance, request=self.request)
        instance.is_active = False
        instance.save(update_fields=["is_active"])
