"""Фильтры каталога тем для REST API приложения ``forum``.

Модуль определяет набор фильтров ``django-filter`` для спискового
эндпоинта тем ``GET /api/topics/``. Каждый фильтр соответствует одному
параметру строки запроса и применяется независимо от остальных, поэтому
несколько параметров можно комбинировать (результат пересекается).
"""

import django_filters

from forum.models import Topic


class TopicFilter(django_filters.FilterSet):
    """Набор фильтров каталога тем.

    Поддерживаются следующие параметры строки запроса:

    * ``category`` — идентификатор категории. В выборку попадают все темы
      этой категории, включая закрытые: фильтр не накладывает ограничений
      на признак ``is_closed``;
    * ``pinned`` — логический признак закрепления темы;
    * ``since`` — дата создания в формате ``ГГГГ-ММ-ДД``. Возвращаются
      темы, созданные в этот день или позже (сравнение по дате, включительно);
    * ``moderated`` — логический признак модерации темы;
    * ``is_closed`` — логический признак закрытия темы.

    Пустое значение параметра не применяет соответствующий фильтр, а при
    отсутствии совпадений возвращается пустая страница.
    """

    category = django_filters.NumberFilter(field_name="category_id")
    pinned = django_filters.BooleanFilter(field_name="pinned")
    since = django_filters.DateFilter(
        field_name="created_at",
        lookup_expr="date__gte",
    )
    moderated = django_filters.BooleanFilter(field_name="moderated")
    is_closed = django_filters.BooleanFilter(field_name="is_closed")

    class Meta:
        """Метаданные набора фильтров.

        Поля перечислены в порядке документации к параметрам запроса.
        """

        model = Topic
        fields = ["category", "pinned", "since", "moderated", "is_closed"]
