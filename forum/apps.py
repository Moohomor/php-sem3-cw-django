"""Конфигурация приложения ``forum``."""

from django.apps import AppConfig


class ForumConfig(AppConfig):
    """Настройки приложения онлайн-форума."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "forum"
    verbose_name = "Онлайн-форум"
