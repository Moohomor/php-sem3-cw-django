"""Тесты поиска по каталогу тем (этап 4, пункты 4 и 5).

Проверяется работа ``SearchFilter`` для ``GET /api/topics/``: поиск идёт
только по заголовку темы, без учёта регистра, по подстроке. Название
категории в поиск не попадает. Поиск доступен без аутентификации.
"""

from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Topic


class TopicSearchTests(APITestCase):
    """Проверки поиска тем по заголовку через параметр ``search``."""

    def setUp(self):
        """Создаёт темы с разными заголовками и категориями для поиска."""
        self.category_python = Category.objects.create(
            name="Python-категория"
        )
        self.category_other = Category.objects.create(name="Прочее")

        self.topic_python_basics = Topic.objects.create(
            title="Python для начинающих",
            category=self.category_python,
        )
        self.topic_python_advanced = Topic.objects.create(
            title="Python advanced",
            category=self.category_python,
        )
        # заголовок без слова python, но категория называется «Python-...»
        self.topic_category_only = Topic.objects.create(
            title="Советы по коду",
            category=self.category_python,
        )
        self.topic_solaris = Topic.objects.create(
            title="Солярис",
            category=self.category_other,
        )
        self.topic_other = Topic.objects.create(
            title="Другая тема",
            category=self.category_other,
        )

    def _result_ids(self, response):
        """Возвращает множество идентификаторов тем из ответа списка."""
        return {item["id"] for item in response.data["results"]}

    def test_search_python_finds_python_topics(self):
        """Поиск ``python`` находит темы с python в заголовке и не берёт лишние."""
        response = self.client.get("/api/topics/", {"search": "python"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.topic_python_basics.pk, self.topic_python_advanced.pk},
        )
        self.assertNotIn(
            self.topic_category_only.pk, self._result_ids(response)
        )
        self.assertNotIn(self.topic_solaris.pk, self._result_ids(response))

    def test_search_is_case_insensitive(self):
        """Поиск ``PYTHON`` в верхнем регистре возвращает тот же набор тем."""
        lowercase = self.client.get("/api/topics/", {"search": "python"})
        uppercase = self.client.get("/api/topics/", {"search": "PYTHON"})
        self.assertEqual(lowercase.status_code, status.HTTP_200_OK)
        self.assertEqual(uppercase.status_code, status.HTTP_200_OK)
        expected = {
            self.topic_python_basics.pk,
            self.topic_python_advanced.pk,
        }
        self.assertEqual(self._result_ids(lowercase), expected)
        self.assertEqual(self._result_ids(uppercase), expected)

    def test_search_uses_substring(self):
        """Поиск по подстроке ``Соляр`` находит тему «Солярис» и исключает прочие."""
        response = self.client.get("/api/topics/", {"search": "Соляр"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self._result_ids(response), {self.topic_solaris.pk})
        self.assertNotIn(self.topic_other.pk, self._result_ids(response))

    def test_search_matches_title_only(self):
        """Поиск не учитывает название категории, только заголовок темы."""
        response = self.client.get("/api/topics/", {"search": "категория"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertNotIn(
            self.topic_category_only.pk, self._result_ids(response)
        )

    def test_search_without_matches_returns_empty_page(self):
        """Поиск без совпадений даёт 200 и пустой список результатов."""
        response = self.client.get("/api/topics/", {"search": "zzz"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_search_works_without_authentication(self):
        """Поиск доступен гостю без аутентификации."""
        # клиент по умолчанию не аутентифицирован
        response = self.client.get("/api/topics/", {"search": "python"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.topic_python_basics.pk, self.topic_python_advanced.pk},
        )
