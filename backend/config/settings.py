from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env", override=False)


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


DEBUG = env_bool("DEBUG", True)
DJANGO_TESTING = env_bool("DJANGO_TESTING", False)
SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("SECRET_KEY is required when DEBUG is false.")
    SECRET_KEY = "development-only-change-me"
if not DEBUG and (
    len(SECRET_KEY) < 32
    or SECRET_KEY.lower() in {"development-only-change-me", "change-me", "changeme"}
    or "replace-with" in SECRET_KEY.lower()
):
    raise ImproperlyConfigured("SECRET_KEY must be a strong production secret.")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "apps.core.apps.CoreConfig",
    "apps.ai_services.apps.AIServicesConfig",
]

MEDIA_STORAGE_BACKEND = os.getenv("MEDIA_STORAGE_BACKEND", "local").lower()
if MEDIA_STORAGE_BACKEND not in {"local", "s3"}:
    raise ImproperlyConfigured("MEDIA_STORAGE_BACKEND must be either 'local' or 's3'.")
if MEDIA_STORAGE_BACKEND == "s3":
    INSTALLED_APPS.append("storages")

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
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
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = os.getenv("DATABASE_URL", "")
DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL or f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}",
        conn_max_age=60 if DATABASE_URL else 0,
        conn_health_checks=bool(DATABASE_URL),
    )
}

AUTH_USER_MODEL = "core.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Kolkata")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
if MEDIA_STORAGE_BACKEND == "s3":
    bucket_name = os.getenv("AWS_STORAGE_BUCKET_NAME", "")
    if not bucket_name:
        raise ImproperlyConfigured(
            "AWS_STORAGE_BUCKET_NAME is required when MEDIA_STORAGE_BACKEND=s3."
        )
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": bucket_name,
            "access_key": os.getenv("AWS_ACCESS_KEY_ID") or None,
            "secret_key": os.getenv("AWS_SECRET_ACCESS_KEY") or None,
            "endpoint_url": os.getenv("AWS_S3_ENDPOINT_URL") or None,
            "region_name": os.getenv("AWS_S3_REGION_NAME", "ap-south-1"),
            "querystring_auth": env_bool("AWS_QUERYSTRING_AUTH", True),
            "default_acl": "private",
            "file_overwrite": False,
        },
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173")
CSRF_COOKIE_NAME = os.getenv("CSRF_COOKIE_NAME", "pmv_csrftoken")
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SAMESITE = os.getenv("CSRF_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

AUTH_COOKIE_ACCESS = os.getenv("AUTH_COOKIE_ACCESS", "pmv_access")
AUTH_COOKIE_REFRESH = os.getenv("AUTH_COOKIE_REFRESH", "pmv_refresh")
AUTH_COOKIE_SECURE = env_bool("AUTH_COOKIE_SECURE", not DEBUG)
AUTH_COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "Lax")
AUTH_COOKIE_DOMAIN = os.getenv("AUTH_COOKIE_DOMAIN") or None
AUTH_COOKIE_PATH = "/"

# Google OAuth is intentionally disabled for launch. These settings provide a
# fail-closed provider boundary without exposing credentials to the frontend.
GOOGLE_AUTH_ENABLED = env_bool("GOOGLE_AUTH_ENABLED", False)
GOOGLE_OAUTH_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
GOOGLE_OAUTH_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
GOOGLE_OAUTH_REDIRECT_URI = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "").strip()
if GOOGLE_AUTH_ENABLED and not all(
    (GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI)
):
    raise ImproperlyConfigured(
        "Google authentication requires its client ID, secret, and redirect URI."
    )

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("apps.core.authentication.CookieJWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PARSER_CLASSES": (
        "apps.core.camel_case.CamelCaseJSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "apps.core.camel_case.CamelCaseJSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    # Exactly one trusted Nginx hop rewrites X-Forwarded-For to the real client IP.
    "NUM_PROXIES": 1,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("ANON_THROTTLE_RATE", "60/hour"),
        "user": os.getenv("USER_THROTTLE_RATE", "1000/hour"),
        "auth": os.getenv("AUTH_THROTTLE_RATE", "10/minute"),
        "ai": os.getenv("AI_THROTTLE_RATE", "5/hour"),
        "public_invitation": os.getenv("PUBLIC_INVITATION_THROTTLE_RATE", "30/hour"),
        "data_export": "2/hour",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "14"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "SIGNING_KEY": os.getenv("JWT_SIGNING_KEY") or SECRET_KEY,
}

if not DEBUG and len(SIMPLE_JWT["SIGNING_KEY"]) < 32:
    raise ImproperlyConfigured("JWT_SIGNING_KEY must be at least 32 characters.")

SPECTACULAR_SETTINGS = {
    "TITLE": "PlanMyValentine API",
    "DESCRIPTION": "Private couple date planning, matching, invitations and memories API.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SECURITY": [{"cookieAuth": []}],
    "APPEND_COMPONENTS": {
        "securitySchemes": {
            "cookieAuth": {
                "type": "apiKey",
                "in": "cookie",
                "name": os.getenv("AUTH_COOKIE_ACCESS", "pmv_access"),
            }
        }
    },
    "ENUM_NAME_OVERRIDES": {
        "SubscriptionPlanEnum": [
            ("free", "Free"),
            ("premium", "Premium"),
            ("founding_lifetime", "Founding Lifetime"),
        ],
    },
}

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "PlanMyValentine <noreply@planmyvalentine.app>"
)
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

CELERY_BROKER_URL = os.getenv(
    "CELERY_BROKER_URL", os.getenv("REDIS_URL", "redis://localhost:6379/0")
)
CELERY_RESULT_BACKEND = os.getenv(
    "CELERY_RESULT_BACKEND", os.getenv("REDIS_URL", "redis://localhost:6379/1")
)
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_EAGER_PROPAGATES = True
INVITATION_RETENTION_DAYS = int(os.getenv("INVITATION_RETENTION_DAYS", "30"))
if INVITATION_RETENTION_DAYS < 1:
    raise ImproperlyConfigured("INVITATION_RETENTION_DAYS must be at least one day.")
CELERY_BEAT_SCHEDULE = {
    "dispatch-milestone-reminders-daily": {
        "task": "apps.core.tasks.dispatch_milestone_reminders",
        "schedule": 3600.0,
    },
    "purge-expired-sensitive-tokens-daily": {
        "task": "apps.core.tasks.purge_expired_tokens",
        "schedule": 86400.0,
    },
}

REDIS_URL = os.getenv("REDIS_URL", "")
CACHES = (
    {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
            "KEY_PREFIX": "planmyvalentine",
            "TIMEOUT": 300,
        }
    }
    if REDIS_URL
    else {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "planmyvalentine-local",
        }
    }
)

AI_PROVIDER = os.getenv("AI_PROVIDER", "mock" if DEBUG else "openai")
if not DEBUG and not DJANGO_TESTING and AI_PROVIDER.lower() != "openai":
    raise ImproperlyConfigured("AI_PROVIDER must be 'openai' in production.")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.6-terra")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_REQUEST_TIMEOUT = float(os.getenv("OPENAI_REQUEST_TIMEOUT", "18"))
OPENAI_TOTAL_DEADLINE = float(os.getenv("OPENAI_TOTAL_DEADLINE", "45"))
OPENAI_MAX_OUTPUT_TOKENS = int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "4096"))
OPENAI_MAX_RETRIES = int(os.getenv("OPENAI_MAX_RETRIES", "1"))
OPENAI_STORE_RESPONSES = env_bool("OPENAI_STORE_RESPONSES", False)
OPENAI_INPUT_COST_PER_MILLION_USD = float(os.getenv("OPENAI_INPUT_COST_PER_MILLION_USD", "0"))
OPENAI_OUTPUT_COST_PER_MILLION_USD = float(os.getenv("OPENAI_OUTPUT_COST_PER_MILLION_USD", "0"))
AI_MONTHLY_FREE_LIMIT = int(os.getenv("AI_MONTHLY_FREE_LIMIT", "3"))
AI_MONTHLY_PREMIUM_LIMIT = int(os.getenv("AI_MONTHLY_PREMIUM_LIMIT", "100"))
TERMS_PRIVACY_VERSION = os.getenv("TERMS_PRIVACY_VERSION", "2026-08-01").strip()
AI_PROCESSING_CONSENT_VERSION = os.getenv("AI_PROCESSING_CONSENT_VERSION", "2026-08-01").strip()
if not TERMS_PRIVACY_VERSION or not AI_PROCESSING_CONSENT_VERSION:
    raise ImproperlyConfigured("Consent policy versions cannot be empty.")
if AI_PROVIDER.lower() == "openai" and not OPENAI_API_KEY:
    raise ImproperlyConfigured("OPENAI_API_KEY is required when AI_PROVIDER=openai.")
if not OPENAI_MODEL.strip():
    raise ImproperlyConfigured("OPENAI_MODEL cannot be empty.")
if (
    OPENAI_REQUEST_TIMEOUT <= 0
    or OPENAI_TOTAL_DEADLINE < OPENAI_REQUEST_TIMEOUT
    or OPENAI_MAX_OUTPUT_TOKENS <= 0
    or OPENAI_MAX_RETRIES < 0
    or OPENAI_INPUT_COST_PER_MILLION_USD < 0
    or OPENAI_OUTPUT_COST_PER_MILLION_USD < 0
):
    raise ImproperlyConfigured("OpenAI timeout/tokens must be positive and retries non-negative.")

if not DEBUG and not DJANGO_TESTING:
    if MEDIA_STORAGE_BACKEND != "s3":
        raise ImproperlyConfigured(
            "Production relationship media must use the private S3 storage backend."
        )
    unsafe_connection_values = (DATABASE_URL, REDIS_URL, CELERY_BROKER_URL)
    if not DATABASE_URL or not REDIS_URL:
        raise ImproperlyConfigured("DATABASE_URL and REDIS_URL are required in production.")
    if any("replace-with" in value.lower() for value in unsafe_connection_values if value):
        raise ImproperlyConfigured(
            "Replace all example database and Redis credentials before production."
        )
    insecure_email_backends = {
        "django.core.mail.backends.console.EmailBackend",
        "django.core.mail.backends.locmem.EmailBackend",
        "django.core.mail.backends.dummy.EmailBackend",
    }
    if EMAIL_BACKEND in insecure_email_backends:
        raise ImproperlyConfigured("Configure a real email backend before running in production.")
    if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend" and not EMAIL_HOST:
        raise ImproperlyConfigured("EMAIL_HOST is required for the SMTP email backend.")
    if not FRONTEND_URL.startswith("https://") or not BACKEND_URL.startswith("https://"):
        raise ImproperlyConfigured("Production frontend and backend URLs must use HTTPS.")
    if any(not origin.startswith("https://") for origin in CORS_ALLOWED_ORIGINS):
        raise ImproperlyConfigured("Production CORS origins must use HTTPS.")
    if any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured("Production CSRF origins must use HTTPS.")

MAX_MEMORY_IMAGE_BYTES = int(os.getenv("MAX_MEMORY_IMAGE_BYTES", str(10 * 1024 * 1024)))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_MEMORY_IMAGE_BYTES + 1024 * 1024

PAYMENT_PROVIDER = (
    os.getenv("PAYMENT_PROVIDER", "mock" if DEBUG or DJANGO_TESTING else "razorpay").strip().lower()
)
PAYMENT_CURRENCY = os.getenv("PAYMENT_CURRENCY", "INR").strip().upper()
PREMIUM_PRICE_SUBUNITS = int(os.getenv("PREMIUM_PRICE_SUBUNITS", "29900"))
PREMIUM_BILLING_DAYS = int(os.getenv("PREMIUM_BILLING_DAYS", "30"))
FOUNDING_LIFETIME_PRICE_SUBUNITS = int(os.getenv("FOUNDING_LIFETIME_PRICE_SUBUNITS", "499900"))
FOUNDING_LIFETIME_ENABLED = env_bool("FOUNDING_LIFETIME_ENABLED", True)
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", DEFAULT_FROM_EMAIL).strip()
PAYMENT_WEBHOOK_MAX_BYTES = int(os.getenv("PAYMENT_WEBHOOK_MAX_BYTES", "262144"))

if PAYMENT_PROVIDER not in {"mock", "razorpay"}:
    raise ImproperlyConfigured("PAYMENT_PROVIDER must be 'mock' or 'razorpay'.")
if len(PAYMENT_CURRENCY) != 3 or not PAYMENT_CURRENCY.isalpha():
    raise ImproperlyConfigured("PAYMENT_CURRENCY must be a three-letter ISO code.")
if PREMIUM_PRICE_SUBUNITS < 10 or FOUNDING_LIFETIME_PRICE_SUBUNITS < 10 or PREMIUM_BILLING_DAYS < 1:
    raise ImproperlyConfigured("Payment prices and billing duration must be positive.")
if PAYMENT_WEBHOOK_MAX_BYTES < 1024:
    raise ImproperlyConfigured("PAYMENT_WEBHOOK_MAX_BYTES is too small.")
if DEBUG or DJANGO_TESTING:
    if PAYMENT_PROVIDER != "mock":
        raise ImproperlyConfigured("Local development and tests must use PAYMENT_PROVIDER=mock.")
elif PAYMENT_PROVIDER != "razorpay":
    raise ImproperlyConfigured("Production requires PAYMENT_PROVIDER=razorpay.")
if (
    not DEBUG
    and not DJANGO_TESTING
    and not all(
        name in os.environ
        for name in ("PREMIUM_PRICE_SUBUNITS", "FOUNDING_LIFETIME_PRICE_SUBUNITS")
    )
):
    raise ImproperlyConfigured(
        "Production requires explicit PREMIUM_PRICE_SUBUNITS and "
        "FOUNDING_LIFETIME_PRICE_SUBUNITS values."
    )
if PAYMENT_PROVIDER == "razorpay" and not all(
    (RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET)
):
    raise ImproperlyConfigured(
        "RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, and RAZORPAY_WEBHOOK_SECRET are required."
    )
if not DEBUG and not DJANGO_TESTING and not CONTACT_EMAIL:
    raise ImproperlyConfigured("CONTACT_EMAIL is required in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "no-referrer"
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.getenv("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
