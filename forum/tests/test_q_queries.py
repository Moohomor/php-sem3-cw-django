"""Тесты запросов с объектами ``Q`` для каталога тем.

Проверяется корректность двух функций из модуля ``forum.queries``:

* ``pinned_or_recent_open_topics`` — закреплённые либо свежие открытые темы
  выбранной категории;
* ``pinned_or_open_moderated_topics`` — закреплённые, открытые или
  модерируемые темы выбранной категории.

Даты создания управляются явно, так как поле ``Topic.created_at``
заполняется автоматически через ``auto_now_add``.
"""

from datetime import date, datetime

from django.test import TestCase
from django.utils import timezone

from forum.models import Category, Topic
from forum.queries import (
    pinned_or_open_moderated_topics,
    pinned_or_recent_open_topics,
)


class QueryOneTests(TestCase):
    """Проверки функции ``pinned_or_recent_open_topics``."""

    def setUp(self):
        """Создаёт категории и темы с разными датами и признаками."""
        self.category_a = Category.objects.create(name="Категория A")
        self.category_b = Category.objects.create(name="Категория B")

        # Категория A: закреплённая старая, но открытая — должна попасть.
        self.pinned_open = self._create_topic(
            "Закреплённая открытая",
            self.category_a,
            created=datetime(2030, 1, 1, 12, 0),
            pinned=True,
            is_closed=False,
        )
        # Категория A: свежая открытая, не закреплена — должна попасть.
        self.recent_open = self._create_topic(
            "Свежая открытая",
            self.category_a,
            created=datetime(2030, 6, 1, 12, 0),
            pinned=False,
            is_closed=False,
        )
        # Категория A: старая открытая — не попадает (до since и не закреплена).
        self.old_open = self._create_topic(
            "Старая открытая",
            self.category_a,
            created=datetime(2030, 1, 1, 12, 0),
            pinned=False,
            is_closed=False,
        )
        # Категория A: закреплённая, но закрытая — не попадает.
        self.pinned_closed = self._create_topic(
            "Закреплённая закрытая",
            self.category_a,
            created=datetime(2030, 1, 1, 12, 0),
            pinned=True,
            is_closed=True,
        )
        # Категория A: свежая, но закрытая — не попадает.
        self.recent_closed = self._create_topic(
            "Свежая закрытая",
            self.category_a,
            created=datetime(2030, 6, 1, 12, 0),
            pinned=False,
            is_closed=True,
        )
        # Категория A: ровно на границе since — должна попасть.
        self.exact_since = self._create_topic(
            "Ровно с даты",
            self.category_a,
            created=datetime(2030, 5, 1, 12, 0),
            pinned=False,
            is_closed=False,
        )
        # Категория B: свежая открытая — не попадает из-за категории.
        self.other_category = self._create_topic(
            "Другая категория",
            self.category_b,
            created=datetime(2030, 6, 1, 12, 0),
            pinned=False,
            is_closed=False,
        )

    def _create_topic(
        self,
        title,
        category,
        created,
        pinned=False,
        is_closed=False,
    ):
        """Создаёт тему и вручную задаёт дату создания."""
        topic = Topic.objects.create(
            title=title,
            category=category,
            pinned=pinned,
            is_closed=is_closed,
        )
        Topic.objects.filter(pk=topic.pk).update(
            created_at=timezone.make_aware(created)
        )
        topic.refresh_from_db()
        return topic

    def _result_ids(self, queryset):
        """Возвращает множество идентификаторов тем из набора."""
        return set(queryset.values_list("pk", flat=True))

    def test_includes_pinned_recent_and_exact_since_topics(self):
        """Включает закреплённую, свежую и попавшую ровно на границу темы."""
        queryset = pinned_or_recent_open_topics(
            self.category_a.pk, date(2030, 5, 1)
        )
        ids = self._result_ids(queryset)
        self.assertIn(self.pinned_open.pk, ids)
        self.assertIn(self.recent_open.pk, ids)
        self.assertIn(self.exact_since.pk, ids)

    def test_excludes_old_closed_and_other_category_topics(self):
        """Исключает старые, закрытые и темы другой категории."""
        queryset = pinned_or_recent_open_topics(
            self.category_a.pk, date(2030, 5, 1)
        )
        ids = self._result_ids(queryset)
        self.assertNotIn(self.old_open.pk, ids)
        self.assertNotIn(self.pinned_closed.pk, ids)
        self.assertNotIn(self.recent_closed.pk, ids)
        self.assertNotIn(self.other_category.pk, ids)

    def test_returns_exact_id_set(self):
        """Возвращает ровно ожидаемый набор идентификаторов."""
        queryset = pinned_or_recent_open_topics(
            self.category_a.pk, date(2030, 5, 1)
        )
        self.assertEqual(
            self._result_ids(queryset),
            {
                self.pinned_open.pk,
                self.recent_open.pk,
                self.exact_since.pk,
            },
        )

    def test_unknown_category_returns_empty(self):
        """Для неизвестной категории результат пуст."""
        queryset = pinned_or_recent_open_topics(
            999_999, date(2030, 5, 1)
        )
        self.assertEqual(queryset.count(), 0)

    def test_ids_are_unique_and_sorted(self):
        """Идентификаторы уникальны, а порядок стабилен между вызовами."""
        ids = list(
            pinned_or_recent_open_topics(
                self.category_a.pk, date(2030, 5, 1)
            ).values_list("pk", flat=True)
        )
        self.assertEqual(len(ids), len(set(ids)))
        second = list(
            pinned_or_recent_open_topics(
                self.category_a.pk, date(2030, 5, 1)
            ).values_list("pk", flat=True)
        )
        self.assertEqual(ids, second)

    def test_sql_contains_or_and_not(self):
        """Сгенерированный SQL содержит логические ``OR`` и ``NOT``."""
        sql = str(
            pinned_or_recent_open_topics(
                self.category_a.pk, date(2030, 5, 1)
            ).query
        )
        self.assertIn(" OR ", sql)
        self.assertIn(" NOT ", sql)


class QueryTwoTests(TestCase):
    """Проверки функции ``pinned_or_open_moderated_topics``."""

    def setUp(self):
        """Создаёт категории и темы с разными признаками."""
        self.category_a = Category.objects.create(name="Категория A")
        self.category_b = Category.objects.create(name="Категория B")

        # Категория A: закреплённая, открытая, модерируемая — попадает.
        self.pinned_moderated = self._create_topic(
            "Закреплённая модерируемая",
            self.category_a,
            pinned=True,
            is_closed=False,
            moderated=True,
        )
        # Категория A: открытая, модерируемая — попадает.
        self.open_moderated = self._create_topic(
            "Открытая модерируемая",
            self.category_a,
            pinned=False,
            is_closed=False,
            moderated=True,
        )
        # Категория A: закреплённая, но без модерации — не попадает.
        self.pinned_unmoderated = self._create_topic(
            "Закреплённая без модерации",
            self.category_a,
            pinned=True,
            is_closed=False,
            moderated=False,
        )
        # Категория A: закрытая, модерируемая — не попадает.
        self.closed_moderated = self._create_topic(
            "Закрытая модерируемая",
            self.category_a,
            pinned=False,
            is_closed=True,
            moderated=True,
        )
        # Категория A: открытая, но без модерации — не попадает.
        self.open_unmoderated = self._create_topic(
            "Открытая без модерации",
            self.category_a,
            pinned=False,
            is_closed=False,
            moderated=False,
        )
        # Категория B: открытая, модерируемая — не попадает из-за категории.
        self.other_category = self._create_topic(
            "Другая категория",
            self.category_b,
            pinned=False,
            is_closed=False,
            moderated=True,
        )

    def _create_topic(
        self,
        title,
        category,
        pinned=False,
        is_closed=False,
        moderated=False,
    ):
        """Создаёт тему с заданными признаками."""
        return Topic.objects.create(
            title=title,
            category=category,
            pinned=pinned,
            is_closed=is_closed,
            moderated=moderated,
        )

    def _result_ids(self, queryset):
        """Возвращает множество идентификаторов тем из набора."""
        return set(queryset.values_list("pk", flat=True))

    def test_includes_pinned_and_open_moderated_topics(self):
        """Включает закреплённую и открытую модерируемые темы."""
        queryset = pinned_or_open_moderated_topics(self.category_a.pk)
        ids = self._result_ids(queryset)
        self.assertIn(self.pinned_moderated.pk, ids)
        self.assertIn(self.open_moderated.pk, ids)

    def test_excludes_unmoderated_closed_and_other_category_topics(self):
        """Исключает немодерируемые, закрытые и темы другой категории."""
        queryset = pinned_or_open_moderated_topics(self.category_a.pk)
        ids = self._result_ids(queryset)
        self.assertNotIn(self.pinned_unmoderated.pk, ids)
        self.assertNotIn(self.closed_moderated.pk, ids)
        self.assertNotIn(self.open_unmoderated.pk, ids)
        self.assertNotIn(self.other_category.pk, ids)

    def test_returns_exact_id_set(self):
        """Возвращает ровно ожидаемый набор идентификаторов."""
        queryset = pinned_or_open_moderated_topics(self.category_a.pk)
        self.assertEqual(
            self._result_ids(queryset),
            {
                self.pinned_moderated.pk,
                self.open_moderated.pk,
            },
        )

    def test_unknown_category_returns_empty(self):
        """Для неизвестной категории результат пуст."""
        queryset = pinned_or_open_moderated_topics(999_999)
        self.assertEqual(queryset.count(), 0)

    def test_ids_are_unique_and_order_is_stable(self):
        """Идентификаторы уникальны, а порядок стабилен между вызовами."""
        ids = list(
            pinned_or_open_moderated_topics(
                self.category_a.pk
            ).values_list("pk", flat=True)
        )
        self.assertEqual(len(ids), len(set(ids)))
        second = list(
            pinned_or_open_moderated_topics(
                self.category_a.pk
            ).values_list("pk", flat=True)
        )
        self.assertEqual(ids, second)

    def test_sql_contains_or_and_not(self):
        """Сгенерированный SQL содержит логические ``OR`` и ``NOT``."""
        sql = str(
            pinned_or_open_moderated_topics(self.category_a.pk).query
        )
        self.assertIn(" OR ", sql)
        self.assertIn(" NOT ", sql)
