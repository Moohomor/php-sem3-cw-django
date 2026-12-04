"""
Настройки проекта ``forum_project`` (онлайн-форум).

Все изменяемые параметры читаются из переменных окружения с безопасными
значениями по умолчанию, пригодными для локальной разработки. Значения
для эксплуатации (``SECRET_KEY``, ``DEBUG``, ``ALLOWED_HOSTS``, путь к базе)
задаются через окружение и не должны храниться в репозитории.
"""

import os
from pathlib import Path

# Базовый каталог проекта: путь, содержащий manage.py.
BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool = False) -> bool:
    """Читает логическое значение из окружения.

    Значения ``1``, ``true``, ``yes`` и ``on`` (без учёта регистра)
    трактуются как истина, остальные — как ложь. Для удобства контейнеров
    поддерживается префикс ``DJANGO_`` (он имеет приоритет).
    """
    raw = os.environ.get(f"DJANGO_{name}")
    if raw is None:
        raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str) -> list[str]:
    """Читает список строк из окружения, разделённый запятыми.

    Сначала проверяется имя с префиксом ``DJANGO_``, затем без него.
    """
    raw = os.environ.get(f"DJANGO_{name}")
    if raw is None:
        raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# Безопасность. В эксплуатации SECRET_KEY и DEBUG задаются через окружение.
SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    "django-insecure-7d$dzc#gr+=z@5qvjzs4g5k4u9+smlgs2@$-ja!gg#*lskjx_)",
)

DEBUG = _env_bool("DEBUG", default=True)

ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")


# Приложения проекта.
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Сторонние приложения.
    "rest_framework",
    "django_filters",
    "simple_history",
    "import_export",
    # Локальные приложения.
    "forum.apps.ForumConfig",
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
    "simple_history.middleware.HistoryRequestMiddleware",
]

ROOT_URLCONF = "forum_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

WSGI_APPLICATION = "forum_project.wsgi.application"


# База данных: путь к SQLite-файлу можно переопределить через DJANGO_DB_PATH.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}


# Валидаторы паролей.
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Локализация.
LANGUAGE_CODE = "ru-ru"

TIME_ZONE = "Europe/Moscow"

USE_I18N = True

USE_TZ = True


# Статические файлы.
STATIC_URL = "static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Django REST Framework. Аутентификация через сессию и Basic (удобно для curl).
# Глобально доступ разрешён; защищённые представления переопределяют политику.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_PAGINATION_CLASS": (
        "forum.pagination.StandardResultsSetPagination"
    ),
    "PAGE_SIZE": 10,
}
