"""Тесты моделей приложения ``forum`` (этап 1.1).

Проверяются поля, ограничения целостности, связи и поведение удаления
для моделей ``Category``, ``Topic`` и ``Post``.
"""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from forum.models import Category, Post, Topic

User = get_user_model()


class CategoryModelTests(TestCase):
    """Проверки модели ``Category``."""

    def test_str_returns_name(self):
        """Строковое представление категории совпадает с её названием."""
        category = Category.objects.create(name="Учёба")
        self.assertEqual(str(category), "Учёба")

    def test_name_is_unique(self):
        """Название категории уникально на уровне базы данных."""
        Category.objects.create(name="Учёба")
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Category.objects.create(name="Учёба")

    def test_ordering_by_name_then_id(self):
        """Категории упорядочены по названию, затем по идентификатору."""
        second = Category.objects.create(name="Обсуждения")
        first = Category.objects.create(name="Практика")
        zero = Category.objects.create(name="Учёба")
        self.assertEqual(
            list(Category.objects.all()),
            [second, first, zero],
        )


class TopicModelTests(TestCase):
    """Проверки модели ``Topic``."""

    def setUp(self):
        """Создаёт категорию для тем."""
        self.category = Category.objects.create(name="Учёба")

    def test_str_returns_title(self):
        """Строковое представление темы совпадает с её заголовком."""
        topic = Topic.objects.create(title="Python", category=self.category)
        self.assertEqual(str(topic), "Python")

    def test_defaults_are_false(self):
        """По умолчанию тема открыта, не закреплена и не модерирована."""
        topic = Topic.objects.create(title="Python", category=self.category)
        self.assertFalse(topic.is_closed)
        self.assertFalse(topic.pinned)
        self.assertFalse(topic.moderated)

    def test_created_at_is_auto_set(self):
        """Дата создания заполняется автоматически при сохранении."""
        topic = Topic.objects.create(title="Python", category=self.category)
        topic.refresh_from_db()
        self.assertIsNotNone(topic.created_at)

    def test_ordering_by_title_then_id(self):
        """Темы упорядочены по заголовку, затем по идентификатору."""
        b_topic = Topic.objects.create(title="B", category=self.category)
        a_first = Topic.objects.create(title="A", category=self.category)
        a_second = Topic.objects.create(title="A", category=self.category)
        self.assertEqual(
            list(Topic.objects.all()),
            [a_first, a_second, b_topic],
        )

    def test_category_related_name(self):
        """Обратная связь ``category.topics`` возвращает темы категории."""
        topic = Topic.objects.create(title="Python", category=self.category)
        self.assertEqual(list(self.category.topics.all()), [topic])
        self.assertEqual(
            Topic._meta.get_field("category").remote_field.related_name,
            "topics",
        )


class PostModelTests(TestCase):
    """Проверки модели ``Post``."""

    def setUp(self):
        """Создаёт пользователя, категорию, тему и сообщение."""
        self.user = User.objects.create_user(
            username="anna", password="anna12345"
        )
        self.category = Category.objects.create(name="Учёба")
        self.topic = Topic.objects.create(
            title="Python для начинающих", category=self.category
        )
        self.post = Post.objects.create(
            topic=self.topic, owner=self.user, body="Как установить Python?"
        )

    def test_str_contains_owner_and_topic(self):
        """Строковое представление содержит автора и заголовок темы."""
        text = str(self.post)
        self.assertTrue(text)
        self.assertIn(self.user.username, text)
        self.assertIn(self.topic.title, text)

    def test_body_max_length_is_2000(self):
        """Поле ``body`` ограничено длиной 2000 символов."""
        field = Post._meta.get_field("body")
        self.assertEqual(field.max_length, 2000)

    def test_topic_related_name(self):
        """Обратная связь ``topic.posts`` возвращает сообщения темы."""
        self.assertEqual(list(self.topic.posts.all()), [self.post])
        self.assertEqual(
            Post._meta.get_field("topic").remote_field.related_name,
            "posts",
        )

    def test_owner_related_name(self):
        """Обратная связь ``user.forum_posts`` возвращает сообщения автора."""
        self.assertEqual(list(self.user.forum_posts.all()), [self.post])
        self.assertEqual(
            Post._meta.get_field("owner").remote_field.related_name,
            "forum_posts",
        )

    def test_ordering_by_id(self):
        """Сообщения упорядочены по идентификатору."""
        second = Post.objects.create(
            topic=self.topic, owner=self.user, body="Второе сообщение"
        )
        self.assertEqual(list(Post.objects.all()), [self.post, second])

    def test_check_constraint_rejects_empty_body(self):
        """Ограничение ``post_body_not_blank`` не допускает пустое тело."""
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Post.objects.create(
                    topic=self.topic, owner=self.user, body=""
                )

    def test_non_empty_body_is_accepted(self):
        """Непустое тело сообщения успешно сохраняется."""
        post = Post.objects.create(
            topic=self.topic, owner=self.user, body="Текст"
        )
        self.assertEqual(Post.objects.filter(pk=post.pk).count(), 1)


class DeletionBehaviourTests(TestCase):
    """Проверки поведения удаления связанных объектов."""

    def setUp(self):
        """Создаёт полную цепочку связанных объектов."""
        self.user = User.objects.create_user(
            username="boris", password="boris12345"
        )
        self.category = Category.objects.create(name="Практика")
        self.topic = Topic.objects.create(
            title="Тестирование API", category=self.category
        )
        self.post = Post.objects.create(
            topic=self.topic, owner=self.user, body="Тесты экономят время"
        )

    def test_deleting_category_with_topics_is_protected(self):
        """Удаление категории с темами запрещено (``PROTECT``)."""
        with self.assertRaises(ProtectedError):
            self.category.delete()

    def test_deleting_topic_with_posts_is_protected(self):
        """Удаление темы с сообщениями запрещено (``PROTECT``)."""
        with self.assertRaises(ProtectedError):
            self.topic.delete()

    def test_deleting_user_cascades_posts(self):
        """Удаление пользователя удаляет его сообщения (``CASCADE``)."""
        user_id = self.user.pk
        self.user.delete()
        self.assertFalse(Post.objects.filter(owner_id=user_id).exists())
