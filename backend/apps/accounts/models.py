import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    CONTRIBUTOR = "contributor", "Contributeur"
    SUPER_ADMIN = "super_admin", "Super administrateur"
    FINANCE = "finance", "Administrateur finances"
    CONTENT = "content", "Administrateur contenu"
    VIEWER = "viewer", "Lecteur (rapports)"


ADMIN_ROLES = {Role.SUPER_ADMIN, Role.FINANCE, Role.CONTENT, Role.VIEWER}


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        email = self.normalize_email(email) if email else None
        user = self.model(email=email, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email=None, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", Role.SUPER_ADMIN)
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Utilisateur unique : contributeur ou administrateur (selon `role`).

    Un contributeur peut s'identifier par e-mail ou téléphone (OTP).
    Un administrateur se connecte par e-mail + mot de passe.
    """

    email = models.EmailField("e-mail", unique=True, null=True, blank=True)
    phone = models.CharField("téléphone", max_length=20, unique=True, null=True, blank=True)
    first_name = models.CharField("prénom", max_length=100, blank=True)
    last_name = models.CharField("nom", max_length=100, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CONTRIBUTOR)
    whatsapp_opt_in = models.BooleanField("accepte WhatsApp", default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "utilisateur"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.full_name or self.email or self.phone or f"Utilisateur #{self.pk}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_platform_admin(self):
        return self.is_superuser or self.role in ADMIN_ROLES


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


class OTPCode(models.Model):
    """Code de vérification à usage unique envoyé par e-mail ou SMS."""

    identifier = models.CharField(max_length=254, db_index=True)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def issue(cls, identifier: str):
        code = f"{secrets.randbelow(1_000_000):06d}"
        # Un seul code actif à la fois par identifiant
        cls.objects.filter(identifier=identifier, used_at__isnull=True).update(used_at=timezone.now())
        otp = cls.objects.create(
            identifier=identifier,
            code_hash=_hash(code),
            expires_at=timezone.now() + timedelta(minutes=settings.OTP_TTL_MINUTES),
        )
        return otp, code

    def verify(self, code: str) -> bool:
        if self.used_at or self.expires_at < timezone.now():
            return False
        if self.attempts >= settings.OTP_MAX_ATTEMPTS:
            return False
        self.attempts += 1
        ok = secrets.compare_digest(self.code_hash, _hash(code))
        if ok:
            self.used_at = timezone.now()
        self.save(update_fields=["attempts", "used_at"])
        return ok
