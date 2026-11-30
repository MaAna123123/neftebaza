"""
Настройки проекта «Нефтебаза» — учёт и автоматизация запасов нефтепродуктов.

AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01 | Первичная конфигурация проекта
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ВНИМАНИЕ: ключ только для учебного/локального запуска.
SECRET_KEY = "django-insecure-oil-depot-2026-dev-key-change-in-production"

DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # локальные приложения
    "accounts",
    "inventory",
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

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "builtins": ["inventory.templatetags.formatting"],
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.context_processors.current_profile",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# SQLite — встроенная СУБД, не требует отдельного сервера.
# Для перехода на PostgreSQL достаточно заменить блок ниже на:
#   "default": {
#       "ENGINE": "django.db.backends.postgresql",
#       "NAME": "oil_depot", "USER": "postgres", "PASSWORD": "...",
#       "HOST": "localhost", "PORT": "5432",
#   }
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {"timeout": 20},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 6}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Авторизация -----------------------------------------------------------
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "inventory:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"
PASSWORD_CHANGE_REDIRECT = "accounts:profile"

MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
