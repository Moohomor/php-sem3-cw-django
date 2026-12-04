"""Сериализаторы REST API приложения ``forum``.

Модуль содержит сериализаторы DRF для сущностей форума. Каталог тем
доступен только для чтения, поэтому все поля сериализатора объявлены
как доступные лишь для чтения.
"""

from rest_framework import serializers

from forum.models import Topic


class TopicSerializer(serializers.ModelSerializer):
    """Сериализатор темы форума для каталога, доступного только для чтения.

    Отдаёт набор сведений, необходимых для отображения темы в списке и
    на детальной странице: идентификаторы, заголовок, название категории,
    флаги состояния и дату создания.
    """

    category_name = serializers.CharField(
        source="category.name",
        read_only=True,
    )

    class Meta:
        """Метаданные сериализатора темы."""

        model = Topic
        fields = (
            "id",
            "title",
            "category",
            "category_name",
            "is_closed",
            "pinned",
            "created_at",
            "moderated",
        )
        read_only_fields = fields
