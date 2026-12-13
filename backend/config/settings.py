"""Paramètres Django du backend Impulxe Care / OuiCare."""
from datetime import timedelta
from pathlib import Path
import os

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return str(env(name, str(default))).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in env(name, default).split(",") if v.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-secret-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Tiers
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    # Applications du projet
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.campaigns",
    "apps.contributions",
    "apps.payments",
    "apps.certificates",
    "apps.notifications",
    "apps.reports",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.parse(
        env("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Abidjan"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.AllowAny",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "600/min",
        "otp_request": "5/min",
        "otp_verify": "10/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "OuiCare / Impulxe Care API",
    "DESCRIPTION": (
        "API REST de la plateforme de collecte caritative à paliers OuiCare "
        "(Impulxe Care). Montants en FCFA (XOF), entiers. "
        "Authentification : JWT (en-tête `Authorization: Bearer <access>`)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "ContributionStatusEnum": "apps.contributions.models.Contribution.Status",
        "ContributionKindEnum": "apps.contributions.models.Contribution.Kind",
        "MilestoneStatusEnum": "apps.campaigns.models.Milestone.Status",
        "CampaignStatusEnum": "apps.campaigns.models.Campaign.Status",
        "PaymentStatusEnum": "apps.payments.models.Payment.Status",
        "NotificationStatusEnum": "apps.notifications.models.Notification.Status",
        "NotificationKindEnum": "apps.notifications.models.Notification.Kind",
        "NotificationChannelEnum": "apps.notifications.models.Notification.Channel",
        "NewsKindEnum": "apps.campaigns.models.NewsPost.Kind",
        "ContributionChannelEnum": "apps.contributions.models.Contribution.Channel",
    },
}

# ---------------------------------------------------------------- CORS
# Origines autorisées quand le frontend est servi par un autre serveur (Live Server, npx serve…).
# Inutile si le frontend est servi par Django lui-même (même origine, voir SERVE_FRONTEND).
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500,http://127.0.0.1:5500,"
    "http://localhost:3000,http://localhost:5173",
)
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

BACKEND_URL = env("BACKEND_URL", "http://localhost:8000").rstrip("/")
# Par défaut le site (dossier Frontend/) est servi par ce backend : même URL.
FRONTEND_URL = (env("FRONTEND_URL") or BACKEND_URL).rstrip("/")
# Page du frontend où l'on revient après le paiement (?reference=…&token=… ajoutés)
PAYMENT_RETURN_PATH = "/" + env("PAYMENT_RETURN_PATH", "merci.html").lstrip("/")

# Sert les pages HTML du dossier Frontend/ à la racine du site (http://localhost:8000/).
# En production derrière nginx, mettre SERVE_FRONTEND=False et laisser nginx servir ce dossier.
FRONTEND_DIR = Path(env("FRONTEND_DIR") or BASE_DIR.parent / "Frontend")
SERVE_FRONTEND = env_bool("SERVE_FRONTEND", True)

# ---------------------------------------------------------------- E-mail
# Adresse de l'équipe OuiCare : reçoit les messages de contact et les propositions de dons matériels.
CONTACT_EMAIL = env("CONTACT_EMAIL", "ouicare007@gmail.com")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "15"))
# Vide = SMTP dès que l'hôte et le mot de passe sont renseignés, sinon affichage dans la console.
EMAIL_BACKEND = env("EMAIL_BACKEND") or (
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST and EMAIL_HOST_PASSWORD
    else "django.core.mail.backends.console.EmailBackend"
)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", f"OuiCare <{CONTACT_EMAIL}>")

# ---------------------------------------------------------------- Paiement
PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", "mock")
SASPAY = {
    "ENV": env("SASPAY_ENV", "sandbox"),
    "SECRET_KEY": env("SASPAY_SECRET_KEY", ""),
    "WEBHOOK_SECRET": env("SASPAY_WEBHOOK_SECRET", ""),
    "FEE_CHARGE_MODE": env("SASPAY_FEE_CHARGE_MODE", ""),
    "TIMEOUT": int(env("SASPAY_TIMEOUT", "15")),
    # SasPay exige customer_email : utilisé si le donateur n'a pas donné d'e-mail
    "FALLBACK_EMAIL": env("SASPAY_FALLBACK_EMAIL", CONTACT_EMAIL),
}

# ---------------------------------------------------------------- OTP
OTP_TTL_MINUTES = int(env("OTP_TTL_MINUTES", "10"))
OTP_MAX_ATTEMPTS = 5
OTP_DEBUG_ECHO = DEBUG and env_bool("OTP_DEBUG_ECHO", True)

WHATSAPP_ENABLED = env_bool("WHATSAPP_ENABLED", False)

ORGANISATION = {
    "name": "Impulxe",
    "platform": "OuiCare",
    "initiative": "Impulxe Care 2026",
    "slogan": "Chaque geste compte.",
    "colors": {
        "primary": "#176B50",
        "secondary": "#7561A8",
        "background": "#F5F1E8",
        "accent": "#E9A36D",
        "text": "#26342E",
    },
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"apps": {"handlers": ["console"], "level": "INFO"}},
}
