"""Регистрация моделей форума в административном сайте Django."""

from django.contrib import admin
from django.http import HttpResponse
from import_export.admin import ExportMixin
from import_export.formats import base_formats
from simple_history.admin import SimpleHistoryAdmin

from forum.models import Category, Post, Topic
from forum.resources import TopicExportResource


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Административное представление категорий форума."""

    list_display = ("id", "name")


@admin.register(Topic)
class TopicAdmin(ExportMixin, SimpleHistoryAdmin):
    """Административное представление тем форума.

    Наследует ``ExportMixin`` (экспорт в XLSX через django-import-export)
    и ``SimpleHistoryAdmin``, поэтому для каждой темы на странице
    административного сайта доступен журнал изменений (``history``),
    сформированный при django-simple-history.
    """

    resource_class = TopicExportResource
    formats = [base_formats.XLSX]
    list_display = (
        "id",
        "title",
        "category",
        "is_closed",
        "pinned",
        "moderated",
        "created_at",
    )
    actions = ["export_all_topics_xlsx", "export_pinned_topics_xlsx"]

    @admin.action(description="Скачать XLSX: все темы")
    def export_all_topics_xlsx(self, request, queryset):
        """Выгружает все темы форума в файл XLSX."""
        resource = self.resource_class()
        dataset = resource.export(queryset=resource.get_export_queryset(request))
        payload = dataset.export("xlsx")
        response = HttpResponse(
            payload,
            content_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
        )
        response["Content-Disposition"] = (
            'attachment; filename="forum_topics_all.xlsx"'
        )
        return response

    @admin.action(description="Скачать XLSX: закреплённые темы")
    def export_pinned_topics_xlsx(self, request, queryset):
        """Выгружает только закреплённые темы форума в файл XLSX."""
        request.export_scope = "pinned"
        resource = self.resource_class()
        dataset = resource.export(queryset=resource.get_export_queryset(request))
        payload = dataset.export("xlsx")
        response = HttpResponse(
            payload,
            content_type=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
        )
        response["Content-Disposition"] = (
            'attachment; filename="forum_topics_pinned.xlsx"'
        )
        return response


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Административное представление сообщений форума."""

    list_display = ("id", "topic", "owner", "body")
