"""Регистрация моделей форума в административном сайте Django."""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from forum.models import Category, Post, Topic


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Административное представление категорий форума."""

    list_display = ("id", "name")


@admin.register(Topic)
class TopicAdmin(SimpleHistoryAdmin):
    """Административное представление тем форума.

    Наследует ``SimpleHistoryAdmin``, поэтому для каждой темы на странице
    административного сайта доступен журнал изменений (``history``),
    сформированный при django-simple-history.
    """

    list_display = (
        "id",
        "title",
        "category",
        "is_closed",
        "pinned",
        "moderated",
        "created_at",
    )


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Административное представление сообщений форума."""

    list_display = ("id", "topic", "owner", "body")
