"""Тесты фильтрации каталога тем (этап 4, пункты 4 и 5).

Проверяется работа набора фильтров ``GET /api/topics/``: по категории,
по признаку закрепления, по дате создания, по признаку модерации и по
признаку закрытия. Отдельно проверяются пустой результат при отсутствии
совпадений и пересечение двух фильтров. Даты создания управляются явно,
так как поле ``Topic.created_at`` заполняется автоматически.
"""

from datetime import datetime

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Topic


class TopicFilterTests(APITestCase):
    """Проверки пяти фильтров каталога тем и их комбинации."""

    def setUp(self):
        """Создаёт две категории и пять тем с разными признаками и датами."""
        self.category_main = Category.objects.create(name="Основная")
        self.category_extra = Category.objects.create(name="Дополнительная")

        # тема 1: основная, закреплена, не модерируется, открыта, 2024-01-01
        self.topic_pinned_old = self._create_topic(
            "Закреплённая старая",
            self.category_main,
            created=datetime(2024, 1, 1, 12, 0),
            pinned=True,
            moderated=False,
            is_closed=False,
        )
        # тема 2: основная, закреплена, модерируется, закрыта, 2024-06-01
        self.topic_pinned_closed = self._create_topic(
            "Закреплённая закрытая",
            self.category_main,
            created=datetime(2024, 6, 1, 12, 0),
            pinned=True,
            moderated=True,
            is_closed=True,
        )
        # тема 3: дополнительная, закреплена, модерируется, открыта, 2024-03-15
        self.topic_extra_pinned = self._create_topic(
            "Новая закреплённая",
            self.category_extra,
            created=datetime(2024, 3, 15, 12, 0),
            pinned=True,
            moderated=True,
            is_closed=False,
        )
        # тема 4: дополнительная, не закреплена, не модерируется, открыта, 2024-02-01
        self.topic_extra_open = self._create_topic(
            "Обычная открытая",
            self.category_extra,
            created=datetime(2024, 2, 1, 12, 0),
            pinned=False,
            moderated=False,
            is_closed=False,
        )
        # тема 5: основная, не закреплена, не модерируется, закрыта, 2024-07-01
        self.topic_closed_plain = self._create_topic(
            "Закрытая без модерации",
            self.category_main,
            created=datetime(2024, 7, 1, 12, 0),
            pinned=False,
            moderated=False,
            is_closed=True,
        )

    def _create_topic(
        self,
        title,
        category,
        created,
        pinned=False,
        moderated=False,
        is_closed=False,
    ):
        """Создаёт тему и вручную задаёт дату создания.

        Поле ``created_at`` заполняется через ``auto_now_add``, поэтому дата
        перезаписывается отдельным запросом ``update`` и объект обновляется.
        """
        topic = Topic.objects.create(
            title=title,
            category=category,
            pinned=pinned,
            moderated=moderated,
            is_closed=is_closed,
        )
        Topic.objects.filter(pk=topic.pk).update(
            created_at=timezone.make_aware(created)
        )
        topic.refresh_from_db()
        return topic

    def _result_ids(self, response):
        """Возвращает множество идентификаторов тем из ответа списка."""
        return {item["id"] for item in response.data["results"]}

    def test_category_filter_returns_topics_including_closed(self):
        """Фильтр ``category`` возвращает темы категории вместе с закрытыми."""
        response = self.client.get(
            "/api/topics/", {"category": self.category_main.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.topic_pinned_old.pk,
                self.topic_pinned_closed.pk,
                self.topic_closed_plain.pk,
            },
        )
        # явно проверяем, что закрытые темы категории не отфильтрованы
        self.assertIn(
            self.topic_pinned_closed.pk, self._result_ids(response)
        )
        self.assertIn(self.topic_closed_plain.pk, self._result_ids(response))

    def test_pinned_filter_returns_only_pinned_and_unpinned(self):
        """Фильтр ``pinned`` делит темы на закреплённые и незакреплённые."""
        pinned = self.client.get("/api/topics/", {"pinned": "true"})
        self.assertEqual(pinned.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(pinned),
            {
                self.topic_pinned_old.pk,
                self.topic_pinned_closed.pk,
                self.topic_extra_pinned.pk,
            },
        )

        unpinned = self.client.get("/api/topics/", {"pinned": "false"})
        self.assertEqual(unpinned.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(unpinned),
            {self.topic_extra_open.pk, self.topic_closed_plain.pk},
        )

    def test_since_filter_uses_inclusive_creation_date(self):
        """Фильтр ``since`` возвращает темы с датой создания не раньше даты."""
        response = self.client.get("/api/topics/", {"since": "2024-03-01"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.topic_pinned_closed.pk,
                self.topic_extra_pinned.pk,
                self.topic_closed_plain.pk,
            },
        )

    def test_moderated_filter_returns_only_moderated_and_not(self):
        """Фильтр ``moderated`` делит темы по признаку модерации."""
        moderated = self.client.get("/api/topics/", {"moderated": "true"})
        self.assertEqual(moderated.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(moderated),
            {self.topic_pinned_closed.pk, self.topic_extra_pinned.pk},
        )

        not_moderated = self.client.get(
            "/api/topics/", {"moderated": "false"}
        )
        self.assertEqual(not_moderated.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(not_moderated),
            {
                self.topic_pinned_old.pk,
                self.topic_extra_open.pk,
                self.topic_closed_plain.pk,
            },
        )

    def test_is_closed_filter_returns_only_open_and_closed(self):
        """Фильтр ``is_closed`` делит темы на открытые и закрытые."""
        opened = self.client.get("/api/topics/", {"is_closed": "false"})
        self.assertEqual(opened.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(opened),
            {
                self.topic_pinned_old.pk,
                self.topic_extra_pinned.pk,
                self.topic_extra_open.pk,
            },
        )

        closed = self.client.get("/api/topics/", {"is_closed": "true"})
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(closed),
            {self.topic_pinned_closed.pk, self.topic_closed_plain.pk},
        )

    def test_filter_without_matches_returns_empty_page(self):
        """Фильтр без совпадений даёт 200, ``count == 0`` и пустой список."""
        response = self.client.get("/api/topics/", {"since": "2030-01-01"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_category_and_pinned_filters_intersect(self):
        """Два фильтра ``category`` и ``pinned`` дают пересечение множеств."""
        response = self.client.get(
            "/api/topics/",
            {"category": self.category_extra.pk, "pinned": "true"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response), {self.topic_extra_pinned.pk}
        )
