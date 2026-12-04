"""Тесты трёх бизнес-правил создания сообщений (этап 8, пункт 12).

Проверяются правила, общие для двух маршрутов создания сообщения:

* ``POST /api/posts/`` — тема передаётся в теле запроса;
* ``POST /api/topics/{id}/create-posts/`` — тема берётся из URL.

Правила:

1. Отправлять сообщения можно только в открытую тему.
2. Текст после удаления ведущих и замыкающих пробельных символов должен
   содержать хотя бы один символ.
3. Длина текста после удаления пробельных символов не превышает 2000
   символов.

Нарушения возвращают ``400`` (для первого правила — ошибка под ключом
``topic``, для остальных — под ключом ``body``), не создают запись и не
изменяют уже существующие записи. Корректные данные дают ``201``, причём
сохраняется текст без ведущих и замыкающих пробелов.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Post, Topic

User = get_user_model()


class RuleOneOpenTopicTests(APITestCase):
    """Проверки первого правила: сообщение только в открытую тему."""

    def setUp(self):
        """Создаёт пользователя, открытую и закрытую темы, а также запись."""
        self.user = User.objects.create_user(
            username="elena", password="elena12345"
        )
        self.category = Category.objects.create(name="Открытость тем")
        self.open_topic = Topic.objects.create(
            title="Открытая тема", category=self.category, is_closed=False
        )
        self.closed_topic = Topic.objects.create(
            title="Закрытая тема", category=self.category, is_closed=True
        )
        self.existing_post = Post.objects.create(
            topic=self.closed_topic,
            owner=self.user,
            body="Ранее сохранённое сообщение",
        )

    def test_post_in_open_topic_returns_201_and_creates_row(self):
        """Сообщение в открытую тему создаётся с ответом 201."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.open_topic.pk, "body": "Сообщение в открытую тему"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.topic, self.open_topic)

    def test_post_in_closed_topic_returns_400_under_topic(self):
        """Сообщение в закрытую тему даёт 400 с ошибкой под ключом ``topic``."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.closed_topic.pk, "body": "Сообщение в закрытую тему"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("topic", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_closed_topic_attempt_preserves_existing_rows(self):
        """Отклонённая попытка не удаляет и не изменяет существующие записи."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.closed_topic.pk, "body": "Ещё одна попытка"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Post.objects.count(), before)
        preserved = Post.objects.get(pk=self.existing_post.pk)
        self.assertEqual(preserved.body, "Ранее сохранённое сообщение")
        self.assertEqual(preserved.topic, self.closed_topic)


class RuleTwoNonBlankBodyTests(APITestCase):
    """Проверки второго правила: текст не должен быть пустым после обрезки."""

    def setUp(self):
        """Создаёт пользователя, категорию и открытую тему."""
        self.user = User.objects.create_user(
            username="ivan", password="ivan12345"
        )
        self.category = Category.objects.create(name="Содержимое сообщений")
        self.topic = Topic.objects.create(
            title="Тема для текстов", category=self.category
        )

    def test_whitespace_only_body_returns_400_under_body(self):
        """Текст из одних пробельных символов даёт 400 под ключом ``body``."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "   \n\t "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_empty_body_returns_400_under_body(self):
        """Пустая строка в тексте даёт 400 под ключом ``body``."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_missing_body_returns_400_under_body(self):
        """Отсутствие поля ``body`` даёт 400 под ключом ``body``."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_surrounding_spaces_are_trimmed_on_success(self):
        """Текст с пробелами по краям сохраняется без этих пробелов."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "  текст  "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.body, "текст")
        self.assertEqual(response.data["body"], "текст")

    def test_whitespace_only_body_returns_400_via_create_posts_action(self):
        """Действие ``create-posts`` также отклоняет пробельный текст."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            f"/api/topics/{self.topic.pk}/create-posts/",
            {"body": "   \n\t "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_surrounding_spaces_are_trimmed_via_create_posts_action(self):
        """Действие ``create-posts`` так же обрезает пробелы по краям."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            f"/api/topics/{self.topic.pk}/create-posts/",
            {"body": "  текст  "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.body, "текст")
        self.assertEqual(response.data["body"], "текст")

    def test_blank_body_has_domain_error_message(self):
        """Пробельный текст даёт доменное сообщение об ошибке под ``body``."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "   \n  "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            "Текст сообщения не может быть пустым.",
            response.data["body"][0],
        )


class RuleThreeLengthTests(APITestCase):
    """Проверки третьего правила: длина текста после обрезки не больше 2000."""

    def setUp(self):
        """Создаёт пользователя, категорию, открытую тему и запись."""
        self.user = User.objects.create_user(
            username="maria", password="maria12345"
        )
        self.category = Category.objects.create(name="Длина сообщений")
        self.topic = Topic.objects.create(
            title="Тема для длины", category=self.category
        )
        self.existing_post = Post.objects.create(
            topic=self.topic,
            owner=self.user,
            body="Существующее сообщение",
        )

    def test_body_of_exactly_2000_chars_returns_201_and_is_stored(self):
        """Текст ровно из 2000 символов создаётся и сохраняется целиком."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        body = "x" * 2000
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": body},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(len(post.body), 2000)
        self.assertEqual(post.body, body)

    def test_body_of_2001_chars_returns_400_without_row(self):
        """Текст из 2001 символа даёт 400 и не создаёт запись."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "x" * 2001},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_body_of_2001_chars_via_create_posts_returns_400_without_row(self):
        """Действие ``create-posts`` отклоняет текст из 2001 символа."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            f"/api/topics/{self.topic.pk}/create-posts/",
            {"body": "x" * 2001},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("body", response.data)
        self.assertEqual(Post.objects.count(), before)

    def test_violation_preserves_existing_rows(self):
        """Нарушение правила длины не изменяет существующие записи."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "x" * 2001},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Post.objects.count(), before)
        preserved = Post.objects.get(pk=self.existing_post.pk)
        self.assertEqual(preserved.body, "Существующее сообщение")

    def test_too_long_body_has_domain_error_message(self):
        """Слишком длинный текст даёт доменное сообщение с пределом длины."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "x" * 2001},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        message = response.data["body"][0]
        self.assertIn("2000", message)
        self.assertIn("Текст сообщения", message)


class SharedRulesTests(APITestCase):
    """Проверки единообразия правил на обоих маршрутах создания."""

    def setUp(self):
        """Создаёт пользователя, категорию и две открытые темы."""
        self.user = User.objects.create_user(
            username="nikita", password="nikita12345"
        )
        self.category = Category.objects.create(name="Общие правила")
        self.first_topic = Topic.objects.create(
            title="Первая общая тема", category=self.category
        )
        self.second_topic = Topic.objects.create(
            title="Вторая общая тема", category=self.category
        )

    def test_whitespace_body_rejected_on_both_routes_without_rows(self):
        """Пробельный текст отклоняется обоими маршрутами без создания строк."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        list_response = self.client.post(
            "/api/posts/",
            {"topic": self.first_topic.pk, "body": "   \n\t "},
            format="json",
        )
        action_response = self.client.post(
            f"/api/topics/{self.second_topic.pk}/create-posts/",
            {"body": "   \n\t "},
            format="json",
        )
        self.assertEqual(
            list_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            action_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(Post.objects.count(), before)

    def test_too_long_body_rejected_on_both_routes_without_rows(self):
        """Слишком длинный текст отклоняется обоими маршрутами без строк."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        list_response = self.client.post(
            "/api/posts/",
            {"topic": self.first_topic.pk, "body": "y" * 2001},
            format="json",
        )
        action_response = self.client.post(
            f"/api/topics/{self.second_topic.pk}/create-posts/",
            {"body": "y" * 2001},
            format="json",
        )
        self.assertEqual(
            list_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            action_response.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(Post.objects.count(), before)

    def test_both_routes_trim_body_identically(self):
        """Оба маршрута сохраняют текст с одинаково обрезанными краями."""
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        body = "  общий текст  "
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
        self.assertEqual(Post.objects.count(), before + 2)
        list_post = Post.objects.get(pk=list_response.data["id"])
        action_post = Post.objects.get(pk=action_response.data["id"])
        self.assertEqual(list_post.body, "общий текст")
        self.assertEqual(action_post.body, "общий текст")
        self.assertEqual(list_response.data["body"], "общий текст")
        self.assertEqual(action_response.data["body"], "общий текст")
