"""Тесты публичного каталога тем REST API (этапы 1.2, 3).

Проверяется доступный только для чтения каталог ``/api/topics/``:
получение списка и детальной записи без аутентификации, набор полей,
поведение для неизвестного идентификатора и запрет изменения данных
любыми HTTP-методами.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Topic

User = get_user_model()


class TopicListReadTests(APITestCase):
    """Проверки чтения списка тем через ``GET /api/topics/``."""

    def setUp(self):
        """Создаёт категорию и несколько тем для каталога."""
        self.category = Category.objects.create(name="Учёба")
        Topic.objects.create(
            title="Введение в Python", category=self.category
        )
        Topic.objects.create(
            title="Установка окружения", category=self.category
        )

    def test_guest_can_list_topics(self):
        """Гость без аутентификации получает список тем со статусом 200."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_has_pagination_keys(self):
        """Ответ списка содержит ключи пагинации DRF."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_list_item_has_expected_fields(self):
        """Каждый элемент списка содержит обязательные поля каталога."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["results"])
        item = response.data["results"][0]
        for key in (
            "id",
            "title",
            "category",
            "category_name",
            "is_closed",
            "pinned",
            "created_at",
            "moderated",
        ):
            self.assertIn(key, item)

    def test_list_item_field_types(self):
        """Поля ``category`` и ``category_name`` имеют правильные типы."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = response.data["results"][0]
        self.assertIsInstance(item["id"], int)
        self.assertIsInstance(item["category"], int)
        self.assertIsInstance(item["category_name"], str)
        self.assertIsInstance(item["is_closed"], bool)
        self.assertIsInstance(item["pinned"], bool)
        self.assertIsInstance(item["moderated"], bool)

    def test_category_name_matches_related_category(self):
        """Поле ``category_name`` содержит название связанной категории."""
        response = self.client.get("/api/topics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data["results"]:
            self.assertEqual(item["category_name"], self.category.name)


class TopicDetailReadTests(APITestCase):
    """Проверки чтения одной темы через ``GET /api/topics/{id}/``."""

    def setUp(self):
        """Создаёт категорию и тему для детального просмотра."""
        self.category = Category.objects.create(name="Практика")
        self.topic = Topic.objects.create(
            title="Отладка тестов", category=self.category
        )

    def test_guest_can_retrieve_topic(self):
        """Гость получает детальную запись темы со статусом 200."""
        response = self.client.get(f"/api/topics/{self.topic.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_detail_has_same_fields_as_list(self):
        """Детальная запись содержит те же обязательные поля каталога."""
        response = self.client.get(f"/api/topics/{self.topic.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in (
            "id",
            "title",
            "category",
            "category_name",
            "is_closed",
            "pinned",
            "created_at",
            "moderated",
        ):
            self.assertIn(key, response.data)
        self.assertEqual(response.data["id"], self.topic.pk)
        self.assertEqual(response.data["title"], self.topic.title)
        self.assertEqual(response.data["category"], self.category.pk)
        self.assertEqual(response.data["category_name"], self.category.name)

    def test_unknown_topic_returns_404(self):
        """Запрос несуществующей темы возвращает статус 404."""
        response = self.client.get("/api/topics/999999/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class TopicListReadOnlyTests(APITestCase):
    """Проверки запрета создания тем через ``POST /api/topics/``."""

    def setUp(self):
        """Создаёт пользователя, категорию и исходную тему."""
        self.user = User.objects.create_user(
            username="vera", password="vera12345"
        )
        self.category = Category.objects.create(name="Обсуждения")
        Topic.objects.create(
            title="Существующая тема", category=self.category
        )

    def test_guest_post_is_not_allowed(self):
        """Гость получает 405 при попытке создать тему."""
        response = self.client.post(
            "/api/topics/",
            {"title": "Новая тема", "category": self.category.pk},
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_authenticated_post_is_not_allowed(self):
        """Аутентифицированный пользователь получает 405 при создании темы."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/topics/",
            {"title": "Новая тема", "category": self.category.pk},
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_post_does_not_change_db(self):
        """Неудачное создание темы не изменяет количество записей."""
        before = Topic.objects.count()
        self.client.force_authenticate(user=self.user)
        self.client.post(
            "/api/topics/",
            {"title": "Новая тема", "category": self.category.pk},
            format="json",
        )
        self.assertEqual(Topic.objects.count(), before)


class TopicDetailReadOnlyTests(APITestCase):
    """Проверки запрета изменения и удаления темы."""

    def setUp(self):
        """Создаёт пользователя, категорию и тему для операций записи."""
        self.user = User.objects.create_user(
            username="gleb", password="gleb12345"
        )
        self.category = Category.objects.create(name="Учёба")
        self.topic = Topic.objects.create(
            title="Защищённая тема", category=self.category
        )

    def test_put_is_not_allowed(self):
        """Метод ``PUT`` над темой запрещён и возвращает 405."""
        self.client.force_authenticate(user=self.user)
        response = self.client.put(
            f"/api/topics/{self.topic.pk}/",
            {"title": "Изменённая тема", "category": self.category.pk},
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_patch_is_not_allowed(self):
        """Метод ``PATCH`` над темой запрещён и возвращает 405."""
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(
            f"/api/topics/{self.topic.pk}/",
            {"title": "Изменённая тема"},
            format="json",
        )
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_delete_is_not_allowed(self):
        """Метод ``DELETE`` над темой запрещён и возвращает 405."""
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(f"/api/topics/{self.topic.pk}/")
        self.assertEqual(
            response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_topic_is_preserved_after_forbidden_requests(self):
        """Запрещённые методы не изменяют и не удаляют тему."""
        self.client.force_authenticate(user=self.user)
        self.client.patch(
            f"/api/topics/{self.topic.pk}/",
            {"title": "Изменённая тема"},
            format="json",
        )
        self.client.delete(f"/api/topics/{self.topic.pk}/")
        self.topic.refresh_from_db()
        self.assertEqual(self.topic.title, "Защищённая тема")
