"""Ресурсы экспорта для приложения forum."""

from import_export import fields, resources

from forum.models import Topic


class TopicExportResource(resources.ModelResource):
    """Ресурс экспорта тем форума в django-import-export."""

    id = fields.Field(attribute="id", column_name="ID")
    category_name = fields.Field(attribute="category_name", column_name="Категория")
    title = fields.Field(attribute="title", column_name="Заголовок темы")
    created_at_human = fields.Field(
        attribute="created_at_human", column_name="Дата создания"
    )
    status = fields.Field(attribute="status", column_name="Статус")
    pinned_label = fields.Field(attribute="pinned_label", column_name="Закреплена")
    moderated_label = fields.Field(
        attribute="moderated_label", column_name="Модерация"
    )

    # Метаданные декларативны: класс служит контейнером настроек
    # django-import-export и не содержит собственных публичных методов.
    class Meta:  # pylint: disable=too-few-public-methods
        """Метаданные ресурса экспорта."""

        model = Topic
        fields = (
            "id",
            "category_name",
            "title",
            "created_at_human",
            "status",
            "pinned_label",
            "moderated_label",
        )
        export_order = fields

    def dehydrate_category_name(self, topic):
        """Возвращает название категории темы."""
        return topic.category.name

    def dehydrate_created_at_human(self, topic):
        """Возвращает дату создания темы в удобном формате."""
        return topic.created_at.strftime("%d.%m.%Y %H:%M")

    def dehydrate_status(self, topic):
        """Возвращает статус темы по-русски."""
        return "Закрыта" if topic.is_closed else "Открыта"

    def dehydrate_pinned_label(self, topic):
        """Возвращает признак закрепления темы по-русски."""
        return "Да" if topic.pinned else "Нет"

    def dehydrate_moderated_label(self, topic):
        """Возвращает признак прохождения модерации по-русски."""
        return "Прошла" if topic.moderated else "Ожидает"

    def get_export_queryset(self, request):
        """Возвращает набор тем для экспорта с учётом области видимости."""
        qs = Topic.objects.select_related("category").order_by("id")
        scope = getattr(request, "export_scope", None) if request else None
        if scope is None and request is not None:
            scope = request.GET.get("scope")
        if scope == "pinned":
            qs = qs.filter(pinned=True)
        return qs
