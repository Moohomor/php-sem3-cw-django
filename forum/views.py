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
from rest_framework.exceptions import ValidationError
from rest_framework.mixins import CreateModelMixin, DestroyModelMixin, ListModelMixin
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ReadOnlyModelViewSet

from forum.filters import TopicFilter
from forum.models import Post, Topic
from forum.serializers import PostSerializer, TopicSerializer


# DRF-вьюсет собирается из многих миксинов и базовых классов фреймворка,
# поэтому число предков задаётся архитектурой DRF, а не кодом приложения.
class TopicViewSet(ReadOnlyModelViewSet):  # pylint: disable=too-many-ancestors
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

    def _paginated_topics(self, queryset):
        """Отдаёт queryset тем страницей DRF."""

        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return Response(self.get_serializer(queryset, many=True).data)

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
        return self._paginated_topics(queryset)

    @action(
        detail=False,
        methods=["get"],
        url_path=r"category/(?P<category_id>\d+)",
    )
    def by_category(self, request, category_id=None):
        """Возвращает постраничный список тем одной категории.

        Категория выбирается целым идентификатором из параметра пути
        ``category/<category_id>``. Действие публичное и не зависит от
        ``filter_queryset``: закрытые темы включаются, а несуществующий
        идентификатор даёт пустую страницу с кодом ``200``. Нечисловой
        идентификатор не совпадает с маршрутом и приводит к ответу ``404``.
        """

        queryset = self.get_queryset().filter(category_id=category_id)
        return self._paginated_topics(queryset)

    @action(detail=False, methods=["get"], url_path="by-query")
    def by_query(self, request):
        """Возвращает постраничный список тем с ручной фильтрацией.

        Параметры ``request.query_params`` разбираются вручную и
        комбинируются пересечением: ``category`` задаёт категорию,
        ``open`` отбирает открытые (``true``/``1``) или закрытые
        (``false``/``0``) темы, а ``moderated`` — модерируемые или нет.
        Неизвестные и нераспознанные значения игнорируются, нечисловой
        ``category`` даёт ошибку ``400``. Действие публичное.
        """

        queryset = self.get_queryset()

        raw_category = request.query_params.get("category")
        if raw_category:
            try:
                category_id = int(raw_category)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    {
                        "category": (
                            "Идентификатор категории должен быть целым числом."
                        )
                    }
                ) from exc
            queryset = queryset.filter(category_id=category_id)

        raw_open = request.query_params.get("open")
        if raw_open is not None:
            value = raw_open.lower()
            if value in ("true", "1"):
                queryset = queryset.filter(is_closed=False)
            elif value in ("false", "0"):
                queryset = queryset.filter(is_closed=True)

        raw_moderated = request.query_params.get("moderated")
        if raw_moderated is not None:
            value = raw_moderated.lower()
            if value in ("true", "1"):
                queryset = queryset.filter(moderated=True)
            elif value in ("false", "0"):
                queryset = queryset.filter(moderated=False)

        return self._paginated_topics(queryset)

    @action(detail=True, methods=["post"], url_path="create-posts")
    def create_posts(self, request, pk=None):  # pylint: disable=unused-argument
        """Создаёт сообщение в теме, выбранной по идентификатору из URL.

        Аргумент ``pk`` не читается напрямую: DRF передаёт его для
        детальных маршрутов, а тема извлекается через ``self.get_object()``.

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


# Набор миксинов ниже выбран явно; итоговое число предков диктуется DRF.
class PostViewSet(  # pylint: disable=too-many-ancestors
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
