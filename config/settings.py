"""Django settings for SchoolAid. Secrets are read from the .env file."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
if not os.getenv("RENDER") and os.getenv("DJANGO_ENV") != "production":
    load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    value = os.getenv(name, default)
    if value is None or (default is None and not value.strip()):
        raise ImproperlyConfigured(f"Set the {name} environment variable (see .env.example).")
    return value


def csv_env(name, default=None):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


ENVIRONMENT = env("DJANGO_ENV", "production" if os.getenv("RENDER") else None)
if ENVIRONMENT not in {"development", "production"}:
    raise ImproperlyConfigured("Choose development or production for DJANGO_ENV.")
PRODUCTION = ENVIRONMENT == "production" or bool(os.getenv("RENDER"))
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = not PRODUCTION and env("DJANGO_DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = csv_env("DJANGO_ALLOWED_HOSTS", "" if PRODUCTION else "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = csv_env("CSRF_TRUSTED_ORIGINS", "")
render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip() if os.getenv("RENDER") else ""
if render_host:
    if render_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(render_host)
    if f"https://{render_host}" not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(f"https://{render_host}")
CSRF_FAILURE_VIEW = "accounts.security.csrf_failure"
SESSION_COOKIE_AGE = 1800
SESSION_SAVE_EVERY_REQUEST = False                                                             
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_HTTPONLY = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True
if PRODUCTION:
    if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
        raise ImproperlyConfigured("Generate a strong production DJANGO_SECRET_KEY.")
    if not ALLOWED_HOSTS or any("*" in host or host.startswith(".") for host in ALLOWED_HOSTS):
        raise ImproperlyConfigured("Use explicit DJANGO_ALLOWED_HOSTS.")
    if not CSRF_TRUSTED_ORIGINS or any(not origin.startswith("https://") or "*" in origin
                                        for origin in CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured("Supply exact HTTPS origins for CSRF_TRUSTED_ORIGINS.")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
                                                                             
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "campus_safety",
    "incident_reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.security.PrivatePagesMiddleware",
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
                "accounts.context_processors.navigation",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DEMO = os.environ.get("SCHOOLAID_DEMO") == "1"
if DEMO and (PRODUCTION or env("DB_BACKEND", "sqlite") != "sqlite"):
    raise ImproperlyConfigured("The demonstration requires local SQLite.")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / ("demo.sqlite3" if DEMO else "db.sqlite3"),
    }
}

DB_BACKEND = env("DB_BACKEND", None if PRODUCTION else "sqlite")
if DB_BACKEND not in {"sqlite", "postgresql"} or (PRODUCTION and DB_BACKEND != "postgresql"):
    raise ImproperlyConfigured("Production requires DB_BACKEND=postgresql.")
if DB_BACKEND == "postgresql":
    sslmode = env("DB_SSLMODE", "require")
    if PRODUCTION and sslmode not in {"require", "verify-ca", "verify-full"}:
        raise ImproperlyConfigured("Production PostgreSQL requires TLS.")
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", "postgres"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST"),
        "PORT": env("DB_PORT", "5432"),
        "OPTIONS": {"sslmode": sslmode, "connect_timeout": 5},
    }


AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Manila"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": (
        "whitenoise.storage.CompressedManifestStaticFilesStorage" if PRODUCTION
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    )},
}
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
WHITENOISE_USE_FINDERS = not PRODUCTION
WHITENOISE_AUTOREFRESH = not PRODUCTION

MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT")) if PRODUCTION else BASE_DIR / ("media-demo" if DEMO else "media")
if PRODUCTION and (not MEDIA_ROOT.is_absolute() or MEDIA_ROOT.resolve().is_relative_to(BASE_DIR.resolve())):
    raise ImproperlyConfigured("Set PRIVATE_MEDIA_ROOT to a private persistent disk outside the project.")
FILE_UPLOAD_PERMISSIONS = 0o600
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o700
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 1

                                                                                       
if PRODUCTION:
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"private": {"()": "accounts.security.PrivateLogFilter"}},
        "handlers": {"safe": {"class": "logging.StreamHandler", "filters": ["private"]}},
        "loggers": {
            name: {"handlers": ["safe"], "level": "WARNING", "propagate": False}
            for name in ("django", "django.server", "django.security", "django.request")
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

                                                                            
MAILERS = {
    "default": {
        "BACKEND": ("django.core.mail.backends.smtp.EmailBackend" if PRODUCTION
                    else "django.core.mail.backends.console.EmailBackend"),
    },
}
