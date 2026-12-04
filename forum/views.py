"""Представления REST API приложения ``forum``.

Модуль содержит публичные представления DRF для сущностей форума. Каталог
тем публичный и доступен только для чтения: гости и аутентифицированные
пользователи могут получать список и детальные записи, но не изменять их.
"""

from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ReadOnlyModelViewSet

from forum.models import Topic
from forum.serializers import TopicSerializer


class TopicViewSet(ReadOnlyModelViewSet):
    """Вьюсет каталога тем, доступный только для чтения.

    Поддерживаются методы ``list`` и ``retrieve``. Стабильный порядок
    записей задаётся мета-классом модели ``Topic`` (по заголовку, затем по
    идентификатору), а постраничная выдача настраивается глобально.
    """

    queryset = Topic.objects.select_related("category")
    serializer_class = TopicSerializer
    permission_classes = [AllowAny]
