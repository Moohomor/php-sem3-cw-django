"""Регистрация моделей форума в административном сайте Django."""

from django.contrib import admin
from django.db.models import Count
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


class PostInline(admin.TabularInline):
    """Табличный inline сообщений на странице темы."""

    model = Post
    extra = 0
    fields = ("owner", "body")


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
        "posts_count",
    )
    search_fields = ("title", "category__name")
    list_filter = ("category", "is_closed", "pinned", "moderated")
    fieldsets = (
        ("Основное", {"fields": ("title", "category")}),
        ("Состояние", {"fields": ("is_closed", "pinned", "moderated")}),
        ("Служебное", {"fields": ("created_at",), "classes": ("collapse",)}),
    )
    readonly_fields = ("created_at",)
    inlines = [PostInline]
    actions = ["export_all_topics_xlsx", "export_pinned_topics_xlsx"]

    def get_queryset(self, request):
        """Возвращает queryset тем с категорией и числом сообщений."""
        queryset = super().get_queryset(request)
        return queryset.select_related("category").annotate(
            posts_total=Count("posts")
        )

    def get_export_queryset(self, request):
        """Возвращает queryset для встроенной страницы экспорта.

        Параметр ``scope`` (``pinned``/``all``) — собственный параметр
        экспорта, а не фильтр списка тем. Без специальной обработки
        ``ChangeList`` из ``ExportMixin`` принял бы его за поле модели
        ``Topic`` и бросил ``IncorrectLookupParameters`` (ошибка 500 на
        странице ``/export/?scope=pinned``). Поэтому ``scope`` временно
        убирается из ``request.GET`` на время построения queryset через
        ``ExportMixin``, после чего здесь отбираются закреплённые темы.
        """
        scope = getattr(request, "export_scope", None)
        if scope is None:
            scope = request.GET.get("scope")
        if scope is None:
            return super().get_export_queryset(request)
        original_get = request.GET
        cleaned_get = original_get.copy()
        cleaned_get.pop("scope", None)
        request.GET = cleaned_get
        try:
            queryset = super().get_export_queryset(request)
        finally:
            request.GET = original_get
        if scope == "pinned":
            queryset = queryset.filter(pinned=True)
        return queryset

    @admin.display(description="Сообщений", ordering="posts_total")
    def posts_count(self, obj):
        """Возвращает количество сообщений в теме.

        В списке тем queryset уже содержит аннотацию ``posts_total``, поэтому
        обращение к ней не порождает дополнительный запрос. Запасной вариант
        через ``posts.count()`` нужен только там, где аннотации нет.
        """
        posts_total = getattr(obj, "posts_total", None)
        if posts_total is not None:
            return posts_total
        return obj.posts.count()

    @admin.action(description="Скачать XLSX: все темы")
    def export_all_topics_xlsx(self, request, _queryset):
        """Выгружает все темы форума в файл XLSX.

        Аргумент ``_queryset`` (выбранные в админке темы) намеренно не
        используется: действие по контракту выгружает весь форум, а не
        только отмеченные строки.
        """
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
    def export_pinned_topics_xlsx(self, request, _queryset):
        """Выгружает только закреплённые темы форума в файл XLSX.

        Аргумент ``_queryset`` (выбранные в админке темы) намеренно не
        используется: действие выгружает все закреплённые темы форума.
        """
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
