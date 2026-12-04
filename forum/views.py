"""Представления REST API приложения ``forum``.

Модуль содержит публичные представления DRF для сущностей форума. Каталог
тем публичный и доступен только для чтения: гости и аутентифицированные
пользователи могут получать список и детальные записи, но не изменять их.
Сообщения пользователя вынесены в отдельный личный вьюсет: он требует
аутентификации и работает только с записями текущего пользователя.
"""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.mixins import CreateModelMixin, DestroyModelMixin, ListModelMixin
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ReadOnlyModelViewSet

from forum.filters import TopicFilter
from forum.models import Post, Topic
from forum.serializers import PostSerializer, TopicSerializer


class TopicViewSet(ReadOnlyModelViewSet):
    """Вьюсет каталога тем, доступный только для чтения.

    Поддерживаются методы ``list`` и ``retrieve``. Стабильный порядок
    записей задаётся мета-классом модели ``Topic`` (по заголовку, затем по
    идентификатору), а постраничная выдача настраивается глобально.

    Список можно фильтровать через ``django-filter`` набором
    :class:`forum.filters.TopicFilter` (параметры ``category``, ``pinned``,
    ``since``, ``moderated`` и ``is_closed``) и искать по заголовку темы
    через параметр ``search``. Оба механизма комбинируются между собой.
    """

    queryset = Topic.objects.select_related("category")
    serializer_class = TopicSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_class = TopicFilter
    search_fields = ["title"]

    def get_permissions(self):
        """Возвращает права доступа в зависимости от действия.

        Создание сообщения через объектное действие ``create-posts``
        требует аутентификации, чтобы автор сообщения мог быть взят из
        ``request.user``. Все остальные действия, включая публичный список
        закреплённых тем и действия только для чтения, используют права,
        объявленные в ``permission_classes`` (``AllowAny``).
        """

        if self.action == "create_posts":
            return [IsAuthenticated()]
        return [permission() for permission in self.permission_classes]

    @action(detail=False, methods=["get"])
    def pinned(self, request):
        """Возвращает постраничный список закреплённых тем.

        Действие публичное: гости и аутентифицированные пользователи
        получают только темы с флагом ``pinned=True``. Параметры фильтрации
        из ``filter_queryset`` и поиск сохраняются, порядок записей задаётся
        мета-классом модели ``Topic`` (по заголовку, затем по
        идентификатору), а выдача оформляется общей пагинацией DRF.
        """

        queryset = self.filter_queryset(self.get_queryset()).filter(pinned=True)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="create-posts")
    def create_posts(self, request, pk=None):
        """Создаёт сообщение в теме, выбранной по идентификатору из URL.

        Тема берётся из адреса действия и имеет приоритет над полем
        ``topic`` в теле запроса, поэтому подмена темы клиентом невозможна.
        Автор сообщения подставляется сервером из ``request.user``. Для
        проверки используется тот же :class:`PostSerializer`, что и в
        ``PostViewSet``, поэтому закрытая тема и некорректный текст дают
        ошибку ``400`` с теми же ключами полей.
        """

        topic = self.get_object()
        data = {"topic": topic.pk, "body": request.data.get("body")}
        serializer = PostSerializer(
            data=data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user)
        return Response(serializer.data, status=201)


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
