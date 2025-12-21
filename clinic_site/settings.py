# clinic_site/settings.py
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# ===== SECURITY / ENV =====
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-secret-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Thumbnails
    "sorl.thumbnail",

    # Local apps
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "clinic_site.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.panel_gate_url",
                "core.context_processors.panel_gate_url",
                "core.context_processors.services_menu",
            ],
        },
    }
]

WSGI_APPLICATION = "clinic_site.wsgi.application"

# ===== DB =====
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ===== AUTH VALIDATORS =====
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "core.validators.ClinicPasswordValidator"},
]

# ===== I18N =====
LANGUAGE_CODE = "fa-ir"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

# ===== STATIC =====
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]  # ✅ فقط یک بار
STATIC_ROOT = BASE_DIR / "staticfiles"    # ✅ برای collectstatic در deploy

# ===== MEDIA =====
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# ===== sorl-thumbnail =====
THUMBNAIL_QUALITY = 85
# THUMBNAIL_FORMAT = "WEBP"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

# External telemedicine provider URL
SNAPP_DOCTOR_URL = "https://snapp.doctor/"

# ===== Panel Gate Config =====
PANEL_BASE_URL = os.getenv("PANEL_BASE_URL", "http://127.0.0.1:8001")
GATE_SHARED_KEY = os.getenv("GATE_SHARED_KEY", "MySecretKey123456")
GATE_TOKEN_TTL_SECONDS = int(os.getenv("GATE_TOKEN_TTL_SECONDS", "120"))
