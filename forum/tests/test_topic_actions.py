"""Тесты дополнительных действий вьюсета тем (этап 5, пункты 6 и 13).

Проверяются два действия, добавленных к каталогу тем через декоратор
``@action``:

* ``GET /api/topics/pinned/`` — публичный список закреплённых тем с
  постраничной выдачей и порядком по заголовку и идентификатору;
* ``POST /api/topics/{id}/create-posts/`` — создание сообщения в теме,
  где тема берётся из URL, а автор — из текущего пользователя.

Отдельно проверяется, что общая валидация и права доступа одинаково
работают для ``/api/posts/`` и для объектного действия ``create-posts``.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Post, Topic

User = get_user_model()


class PinnedActionTests(APITestCase):
    """Проверки публичного действия ``GET /api/topics/pinned/``."""

    def setUp(self):
        """Создаёт категорию и темы с разными признаками закрепления."""
        self.category = Category.objects.create(name="Закрепления")
        self.pinned_open = Topic.objects.create(
            title="Бета",
            category=self.category,
            pinned=True,
            is_closed=False,
        )
        self.pinned_closed = Topic.objects.create(
            title="Альфа",
            category=self.category,
            pinned=True,
            is_closed=True,
        )
        self.unpinned_open = Topic.objects.create(
            title="Гамма",
            category=self.category,
            pinned=False,
            is_closed=False,
        )

    def test_guest_gets_pinned_list_with_200(self):
        """Гость без аутентификации получает список закреплённых тем."""
        response = self.client.get("/api/topics/pinned/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_pinned_list_has_pagination_keys(self):
        """Ответ действия содержит ключи пагинации DRF."""
        response = self.client.get("/api/topics/pinned/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_pinned_list_contains_only_pinned_topics(self):
        """В выдаче присутствуют только закреплённые темы."""
        response = self.client.get("/api/topics/pinned/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(
            set(ids),
            {self.pinned_open.pk, self.pinned_closed.pk},
        )
        self.assertNotIn(self.unpinned_open.pk, ids)
        for item in response.data["results"]:
            self.assertTrue(item["pinned"])

    def test_closed_pinned_topic_is_included(self):
        """Закрытая закреплённая тема не исключается из выдачи."""
        response = self.client.get("/api/topics/pinned/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(self.pinned_closed.pk, ids)

    def test_pinned_list_ordered_by_title_then_id(self):
        """Порядок выдачи задаётся заголовком, затем идентификатором."""
        duplicate_first = Topic.objects.create(
            title="Дельта",
            category=self.category,
            pinned=True,
        )
        duplicate_second = Topic.objects.create(
            title="Дельта",
            category=self.category,
            pinned=True,
        )
        response = self.client.get("/api/topics/pinned/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        actual = [
            (item["title"], item["id"]) for item in response.data["results"]
        ]
        expected = [
            (self.pinned_closed.title, self.pinned_closed.pk),
            (self.pinned_open.title, self.pinned_open.pk),
            (duplicate_first.title, duplicate_first.pk),
            (duplicate_second.title, duplicate_second.pk),
        ]
        expected.sort(key=lambda pair: (pair[0], pair[1]))
        self.assertEqual(actual, expected)


class CreatePostsActionTests(APITestCase):
    """Проверки действия ``POST /api/topics/{id}/create-posts/``."""

    def setUp(self):
        """Создаёт пользователей, категорию, открытую и закрытую темы."""
        self.user = User.objects.create_user(
            username="olga", password="olga12345"
        )
        self.other = User.objects.create_user(
            username="pavel", password="pavel12345"
        )
        self.category = Category.objects.create(name="Обсуждения")
        self.topic = Topic.objects.create(
            title="Открытая тема", category=self.category
        )
        self.closed_topic = Topic.objects.create(
            title="Закрытая тема",
            category=self.category,
            is_closed=True,
        )
        self.existing_post = Post.objects.create(
            topic=self.closed_topic,
            owner=self.user,
            body="Старое сообщение в закрытой теме",
        )

    def _url(self, topic):
        """Возвращает адрес действия создания сообщения для темы."""
        return f"/api/topics/{topic.pk}/create-posts/"

    def test_valid_create_returns_201_and_expected_fields(self):
        """Валидное создание даёт 201 и корректные поля ответа."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            self._url(self.topic),
            {"body": "Сообщение через действие"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.topic, self.topic)
        self.assertEqual(post.owner, self.user)
        self.assertEqual(post.body, "Сообщение через действие")
        for key in (
            "id",
            "topic",
            "topic_title",
            "owner",
            "owner_username",
            "body",
        ):
            self.assertIn(key, response.data)
        self.assertEqual(response.data["topic"], self.topic.pk)
        self.assertEqual(response.data["topic_title"], self.topic.title)
        self.assertEqual(response.data["owner"], self.user.pk)
        self.assertEqual(response.data["owner_username"], self.user.username)
        self.assertEqual(response.data["body"], "Сообщение через действие")

    def test_client_sent_topic_is_ignored(self):
        """Присланная клиентом тема игнорируется, побеждает тема из URL."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            self._url(self.topic),
            {"body": "Подмена темы", "topic": self.closed_topic.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.topic, self.topic)
        self.assertEqual(response.data["topic"], self.topic.pk)

    def test_anonymous_create_returns_403_without_row(self):
        """Создание без аутентификации даёт 403 и не добавляет запись."""
        before = Post.objects.count()
        response = self.client.post(
            self._url(self.topic),
            {"body": "Анонимное сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Post.objects.count(), before)

    def test_unknown_topic_returns_404_without_row(self):
        """Несуществующая тема в URL даёт 404 и не создаёт запись."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/topics/999999/create-posts/",
            {"body": "В несуществующую тему"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Post.objects.count(), before)

    def test_closed_topic_returns_400_without_extra_row(self):
        """Закрытая тема даёт 400, новую запись не создаёт, прежняя остаётся."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            self._url(self.closed_topic),
            {"body": "Попытка в закрытую тему"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("topic", response.data)
        self.assertEqual(Post.objects.count(), before)
        self.assertTrue(Post.objects.filter(pk=self.existing_post.pk).exists())

    def test_closed_topic_detail_remains_readable(self):
        """Закрытая тема по-прежнему доступна через ``GET /api/topics/{id}/``."""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(f"/api/topics/{self.closed_topic.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_closed"])

    def test_missing_body_returns_400_without_row(self):
        """Отсутствие текста сообщения даёт 400 и не создаёт запись."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            self._url(self.topic),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_too_long_body_returns_400_without_row(self):
        """Текст длиннее 2000 символов даёт 400 и не создаёт запись."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            self._url(self.topic),
            {"body": "x" * 2001},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)


class SharedValidationTests(APITestCase):
    """Проверки единой валидации ``/api/posts/`` и ``create-posts``."""

    def setUp(self):
        """Создаёт пользователя, категорию и две открытые темы."""
        self.user = User.objects.create_user(
            username="rita", password="rita12345"
        )
        self.category = Category.objects.create(name="Проверки")
        self.first_topic = Topic.objects.create(
            title="Первая тема", category=self.category
        )
        self.second_topic = Topic.objects.create(
            title="Вторая тема", category=self.category
        )

    def test_same_invalid_payload_rejected_on_both_routes(self):
        """Одинаково невалидный текст отклоняется обоими маршрутами."""
        self.client.force_authenticate(user=self.user)
        payload = {"body": "y" * 2001}
        before = Post.objects.count()
        list_response = self.client.post(
            "/api/posts/",
            {"topic": self.first_topic.pk, "body": payload["body"]},
            format="json",
        )
        action_response = self.client.post(
            f"/api/topics/{self.second_topic.pk}/create-posts/",
            payload,
            format="json",
        )
        self.assertEqual(
            list_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            action_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(Post.objects.count(), before)

    def test_same_valid_body_accepted_on_both_routes(self):
        """Одинаково валидный текст принимается обоими маршрутами."""
        self.client.force_authenticate(user=self.user)
        body = "Общий текст сообщения"
        list_response = self.client.post(
            "/api/posts/",
            {"topic": self.first_topic.pk, "body": body},
            format="json",
        )
        action_response = self.client.post(
            f"/api/topics/{self.second_topic.pk}/create-posts/",
            {"body": body},
            format="json",
        )
        self.assertEqual(list_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(action_response.status_code, status.HTTP_201_CREATED)
        list_post = Post.objects.get(pk=list_response.data["id"])
        action_post = Post.objects.get(pk=action_response.data["id"])
        self.assertEqual(list_post.owner, self.user)
        self.assertEqual(action_post.owner, self.user)
        self.assertEqual(list_post.body, body)
        self.assertEqual(action_post.body, body)
        self.assertEqual(action_post.topic, self.second_topic)
