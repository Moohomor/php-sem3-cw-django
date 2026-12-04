"""Тесты настройки пагинации каталога тем (этап 3).

Проверяется постраничная выдача ``/api/topics/``: количество записей,
границы страниц, стабильный порядок сортировки и класс пагинации с
размером страницы 10.
"""

from django.conf import settings
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Topic


class PaginationCountTests(APITestCase):
    """Проверки разбиения каталога из 11 тем на две страницы."""

    def setUp(self):
        """Создаёт категорию и 11 тем с уникальными заголовками."""
        self.category = Category.objects.create(name="Учёба")
        for number in range(1, 12):
            Topic.objects.create(
                title=f"Тема {number:02d}", category=self.category
            )

    def test_count_reports_total_number_of_topics(self):
        """Поле ``count`` содержит общее количество тем (11)."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 11)

    def test_first_page_has_exactly_ten_results(self):
        """Первая страница содержит ровно 10 записей."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 10)

    def test_first_page_has_next_link(self):
        """Первая страница содержит ссылку на следующую страницу."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["next"])
        self.assertIsNone(response.data["previous"])

    def test_second_page_has_exactly_one_result(self):
        """Вторая страница содержит ровно одну запись."""
        response = self.client.get("/api/topics/?page=2")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_second_page_has_previous_link(self):
        """Вторая страница содержит ссылку на предыдущую страницу."""
        response = self.client.get("/api/topics/?page=2")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["previous"])
        self.assertIsNone(response.data["next"])

    def test_pages_do_not_repeat_topics(self):
        """Объединение страниц содержит 11 уникальных идентификаторов."""
        first = self.client.get("/api/topics/")
        second = self.client.get("/api/topics/?page=2")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        first_ids = [item["id"] for item in first.data["results"]]
        second_ids = [item["id"] for item in second.data["results"]]
        all_ids = first_ids + second_ids
        self.assertEqual(len(all_ids), 11)
        self.assertEqual(len(set(all_ids)), 11)
        self.assertFalse(set(first_ids) & set(second_ids))


class PaginationOrderTests(APITestCase):
    """Проверки стабильного порядка тем в каталоге."""

    def setUp(self):
        """Создаёт категорию для проверки сортировки тем."""
        self.category = Category.objects.create(name="Практика")

    def test_results_are_sorted_by_title(self):
        """Темы расположены в порядке возрастания заголовков."""
        titles = ["Дельта", "Альфа", "Морж", "Яблоко", "Бета"]
        for title in titles:
            Topic.objects.create(title=title, category=self.category)
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        result_titles = [item["title"] for item in response.data["results"]]
        self.assertEqual(result_titles, sorted(titles))

    def test_duplicate_titles_are_ordered_by_id(self):
        """Одинаковые заголовки идут в порядке возрастания id."""
        first = Topic.objects.create(
            title="Повтор", category=self.category
        )
        second = Topic.objects.create(
            title="Повтор", category=self.category
        )
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(ids, [first.pk, second.pk])
        self.assertLess(first.pk, second.pk)


class PaginationConfigTests(APITestCase):
    """Проверки класса пагинации и глобальной настройки DRF."""

    def test_standard_pagination_page_size_is_ten(self):
        """Класс ``StandardResultsSetPagination`` задаёт размер страницы 10."""
        from forum.pagination import StandardResultsSetPagination

        self.assertEqual(StandardResultsSetPagination.page_size, 10)

    def test_default_pagination_class_setting(self):
        """Глобальная настройка указывает на класс каталога."""
        self.assertEqual(
            settings.REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"],
            "forum.pagination.StandardResultsSetPagination",
        )
