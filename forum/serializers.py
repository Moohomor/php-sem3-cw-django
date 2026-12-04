"""Сериализаторы REST API приложения ``forum``.

Модуль содержит сериализаторы DRF для сущностей форума. Каталог тем
доступен только для чтения, поэтому все поля сериализатора объявлены
как доступные лишь для чтения.
"""

from rest_framework import serializers

from forum.models import Post, Topic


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


class PostSerializer(serializers.ModelSerializer):
    """Сериализатор сообщения форума для личного API.

    Автор сообщения определяется на сервере по ``request.user`` и не может
    быть подменён клиентом, поэтому поле ``owner`` доступно только для
    чтения. Поля ``topic`` и ``body`` доступны для записи при создании
    сообщения. Дополнительно отдаются производные поля ``topic_title`` и
    ``owner_username`` для удобства отображения.
    """

    body = serializers.CharField(
        trim_whitespace=False,
        allow_blank=True,
    )
    topic_title = serializers.CharField(
        source="topic.title",
        read_only=True,
    )
    owner_username = serializers.CharField(
        source="owner.username",
        read_only=True,
    )

    class Meta:
        """Метаданные сериализатора сообщения."""

        model = Post
        fields = (
            "id",
            "topic",
            "topic_title",
            "owner",
            "owner_username",
            "body",
        )
        read_only_fields = ("id", "owner", "topic_title", "owner_username")

    def validate_topic(self, value):
        """Запрещает отправку сообщений в закрытую тему.

        Проверяет флаг ``is_closed`` у выбранной темы и при необходимости
        возбуждает ошибку валидации, которая в ответе API будет привязана
        к ключу ``topic``.
        """

        if value.is_closed:
            raise serializers.ValidationError(
                "Тема закрыта: новые сообщения запрещены."
            )
        return value

    def validate_body(self, value):
        """Проверяет текст сообщения по доменным правилам.

        Текст обрезается от ведущих и замыкающих пробельных символов:
        пустой после обрезки текст запрещён, а его длина не должна
        превышать 2000 символов. Сохраняется именно обрезанный текст.
        """

        body = value.strip()
        if not body:
            raise serializers.ValidationError(
                "Текст сообщения не может быть пустым."
            )
        if len(body) > 2000:
            raise serializers.ValidationError(
                "Текст сообщения не должен превышать 2000 символов."
            )
        return body
