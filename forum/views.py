"""Представления REST API приложения ``forum``.

Модуль содержит публичные представления DRF для сущностей форума. Каталог
тем публичный и доступен только для чтения: гости и аутентифицированные
пользователи могут получать список и детальные записи, но не изменять их.
Сообщения пользователя вынесены в отдельный личный вьюсет: он требует
аутентификации и работает только с записями текущего пользователя.
"""

from rest_framework.mixins import CreateModelMixin, DestroyModelMixin, ListModelMixin
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.viewsets import GenericViewSet, ReadOnlyModelViewSet

from forum.models import Post, Topic
from forum.serializers import PostSerializer, TopicSerializer


class TopicViewSet(ReadOnlyModelViewSet):
    """Вьюсет каталога тем, доступный только для чтения.

    Поддерживаются методы ``list`` и ``retrieve``. Стабильный порядок
    записей задаётся мета-классом модели ``Topic`` (по заголовку, затем по
    идентификатору), а постраничная выдача настраивается глобально.
    """

    queryset = Topic.objects.select_related("category")
    serializer_class = TopicSerializer
    permission_classes = [AllowAny]


class PostViewSet(
    ListModelMixin,
    CreateModelMixin,
    DestroyModelMixin,
    GenericViewSet,
):
    """Вьюсет личных сообщений текущего пользователя.

    Поддерживаются методы ``list``, ``create`` и ``destroy``. Доступ
    открыт только аутентифицированным пользователям. Автор сообщения при
    создании подставляется сервером из ``request.user``; выборка и удаление
    ограничены собственными записями, поэтому обращение к чужой записи
    приводит к ответу ``404``.
    """

    serializer_class = PostSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Возвращает сообщения только текущего пользователя.

        Связанные объекты темы и автора подгружаются заранее, чтобы
        избежать дополнительных запросов при сериализации.
        """

        return Post.objects.select_related("topic", "owner").filter(
            owner=self.request.user
        )

    def perform_create(self, serializer):
        """Сохраняет сообщение с автором, равным текущему пользователю."""

        serializer.save(owner=self.request.user)
