"""Модели приложения ``forum`` (этап 1.1).

Модуль описывает структуру онлайн-форума: категории, темы и сообщения.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from simple_history.models import HistoricalRecords


class Category(models.Model):
    """Категория форума, объединяющая темы по общей тематике."""

    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Название",
    )

    class Meta:
        """Метаданные модели категории."""

        ordering = ["name", "id"]
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self) -> str:
        """Возвращает название категории."""
        return self.name


class Topic(models.Model):
    """Тема обсуждения внутри категории форума.

    Для темы включена историчность (``django-simple-history``): каждое
    создание и изменение сохраняется в отдельной исторической таблице и
    доступно через менеджер ``Topic.history``. Пользователь, выполнивший
    изменение, атрибутируется через ``_history_user``.
    """

    history = HistoricalRecords()

    title = models.CharField(
        max_length=200,
        verbose_name="Заголовок",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="topics",
        verbose_name="Категория",
    )
    is_closed = models.BooleanField(
        default=False,
        verbose_name="Закрыта",
    )
    pinned = models.BooleanField(
        default=False,
        verbose_name="Закреплена",
    )
    moderated = models.BooleanField(
        default=False,
        verbose_name="Модерируется",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата создания",
    )

    class Meta:
        """Метаданные модели темы."""

        ordering = ["title", "id"]
        verbose_name = "Тема"
        verbose_name_plural = "Темы"

    def __str__(self) -> str:
        """Возвращает заголовок темы."""
        return self.title


class Post(models.Model):
    """Сообщение пользователя в теме форума."""

    topic = models.ForeignKey(
        Topic,
        on_delete=models.PROTECT,
        related_name="posts",
        verbose_name="Тема",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="forum_posts",
        verbose_name="Автор",
    )
    body = models.TextField(
        max_length=2000,
        verbose_name="Текст сообщения",
    )

    class Meta:
        """Метаданные модели сообщения."""

        ordering = ["id"]
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        constraints = [
            models.CheckConstraint(
                condition=~Q(body=""),
                name="post_body_not_blank",
            ),
        ]

    def __str__(self) -> str:
        """Возвращает описание сообщения с автором и темой."""
        return f"{self.owner.username}: {self.topic.title}"
