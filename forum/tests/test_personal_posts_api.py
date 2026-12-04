"""Тесты личных сообщений REST API (этапы 2.1, 2.2).

Проверяется API ли personal-сообщений ``/api/posts/``: создание сообщения
от имени аутентифицированного пользователя, выдача только собственных
записей, удаление собственных сообщений и запрет любых операций без
аутентификации. Отдельно проверяется базовое бизнес-правило: отправлять
сообщения можно только в открытую тему.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Post, Topic

User = get_user_model()


class PostCreateTests(APITestCase):
    """Проверки создания сообщения через ``POST /api/posts/``."""

    def setUp(self):
        """Создаёт пользователя, категорию и открытую тему."""
        self.user = User.objects.create_user(
            username="anna", password="anna12345"
        )
        self.category = Category.objects.create(name="Обсуждения")
        self.topic = Topic.objects.create(
            title="Открытая тема", category=self.category

        )

    def test_valid_create_returns_201_and_owner(self):
        """Валидное создание возвращает 201, запись добавлена, автор верный."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Первое сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.owner, self.user)
        self.assertEqual(post.topic, self.topic)
        self.assertEqual(post.body, "Первое сообщение")
        self.assertEqual(response.data["owner"], self.user.pk)

    def test_new_post_response_has_topic_title_and_owner_username(self):
        """Ответ на создание содержит ``topic_title`` и ``owner_username``."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["topic_title"], self.topic.title)
        self.assertEqual(response.data["owner_username"], self.user.username)
        for key in ("id", "topic", "topic_title", "owner", "owner_username", "body"):
            self.assertIn(key, response.data)
        self.assertEqual(response.data["body"], "Сообщение")

    def test_client_sent_owner_is_ignored(self):
        """Присланный клиентом ``owner`` игнорируется в пользу ``request.user``."""
        other = User.objects.create_user(
            username="boris", password="boris12345"
        )
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/posts/",
            {
                "topic": self.topic.pk,
                "body": "Подмена автора",
                "owner": other.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.owner, self.user)
        self.assertEqual(response.data["owner"], self.user.pk)

    def test_invalid_topic_returns_400_without_row(self):
        """Несуществующий идентификатор темы даёт 400 и не создаёт запись."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": 999999, "body": "В никуда"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("topic", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_closed_topic_returns_400_without_extra_row(self):
        """Закрытая тема даёт 400, новую запись не создаёт, прежняя остаётся."""
        self.topic.is_closed = True
        self.topic.save(update_fields=["is_closed"])
        existing = Post.objects.create(
            topic=self.topic,
            owner=self.user,
            body="Старое сообщение в закрытой теме",
        )
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Попытка в закрытую тему"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("topic", response.data)
        self.assertEqual(Post.objects.count(), before)
        self.assertTrue(Post.objects.filter(pk=existing.pk).exists())

    def test_closed_topic_detail_remains_readable(self):
        """Закрытая тема по-прежнему доступна через ``GET /api/topics/{id}/``."""
        self.topic.is_closed = True
        self.topic.save(update_fields=["is_closed"])
        response = self.client.get(f"/api/topics/{self.topic.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_closed"])

    def test_anonymous_post_returns_403_and_db_unchanged(self):
        """Создание без аутентификации даёт 403 и не меняет базу."""
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Анонимное сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Post.objects.count(), before)


class PostListTests(APITestCase):
    """Проверки выдачи сообщений через ``GET /api/posts/``."""

    def setUp(self):
        """Создаёт двух пользователей, тему и сообщения каждого из них."""
        self.first = User.objects.create_user(
            username="vera", password="vera12345"
        )
        self.second = User.objects.create_user(
            username="gleb", password="gleb12345"
        )
        self.category = Category.objects.create(name="Практика")
        self.topic = Topic.objects.create(
            title="Общая тема", category=self.category
        )
        self.first_post = Post.objects.create(
            topic=self.topic, owner=self.first, body="Сообщение Веры"
        )
        self.second_post = Post.objects.create(
            topic=self.topic, owner=self.second, body="Сообщение Глеба"
        )

    def test_user_sees_only_own_posts(self):
        """Пользователь получает 200 только со своими сообщениями."""
        self.client.force_authenticate(user=self.first)
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(ids, [self.first_post.pk])
        self.assertNotIn(self.second_post.pk, ids)
        self.assertTrue(Post.objects.filter(pk=self.second_post.pk).exists())
        self.assertEqual(Post.objects.count(), 2)

    def test_list_has_pagination_keys(self):
        """Ответ списка содержит ключи пагинации DRF."""
        self.client.force_authenticate(user=self.first)
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)
        self.assertEqual(
            response.data["count"], self.first.forum_posts.count()
        )

    def test_list_item_has_expected_fields(self):
        """Элемент списка содержит обязательные поля сообщения."""
        self.client.force_authenticate(user=self.first)
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = response.data["results"][0]
        for key in ("id", "topic", "topic_title", "owner", "owner_username", "body"):
            self.assertIn(key, item)
        self.assertEqual(item["topic_title"], self.topic.title)
        self.assertEqual(item["owner_username"], self.first.username)

    def test_unauthenticated_list_returns_403(self):
        """Список без аутентификации недоступен и возвращает 403."""
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class PostDeleteTests(APITestCase):
    """Проверки удаления сообщения через ``DELETE /api/posts/{id}/``."""

    def setUp(self):
        """Создаёт двух пользователей, тему и сообщение первого."""
        self.owner = User.objects.create_user(
            username="dina", password="dina12345"
        )
        self.other = User.objects.create_user(
            username="egor", password="egor12345"
        )
        self.category = Category.objects.create(name="Учёба")
        self.topic = Topic.objects.create(
            title="Тема для удаления", category=self.category
        )
        self.post = Post.objects.create(
            topic=self.topic, owner=self.owner, body="Сообщение для удаления"
        )

    def test_delete_own_post_returns_204_and_removes_row(self):
        """Удаление своего сообщения возвращает 204 и убирает запись."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(f"/api/posts/{self.post.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_delete_foreign_post_returns_404_and_keeps_row(self):
        """Удаление чужого сообщения даёт 404, запись сохраняется."""
        self.client.force_authenticate(user=self.other)
        response = self.client.delete(f"/api/posts/{self.post.pk}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_delete_unknown_post_returns_404(self):
        """Удаление несуществующего сообщения возвращает 404."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete("/api/posts/999999/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_anonymous_returns_403(self):
        """Удаление без аутентификации возвращает 403, запись сохраняется."""
        response = self.client.delete(f"/api/posts/{self.post.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())
