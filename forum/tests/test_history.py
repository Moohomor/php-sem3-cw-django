"""Тесты историчности модели ``Topic`` (этап 6, пункт 7).

Проверяется интеграция ``django-simple-history``: наличие менеджера
``Topic.history`` и исторической таблицы, запись версий при создании и
изменении темы, атрибуция пользователя через ``_history_user``, а также
доступность журнала изменений на странице административного сайта.
"""

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase

from forum.models import Category, Topic

# django-simple-history атрибутирует автора изменения через ``_history_user``;
# это документированный публичный хук библиотеки, а не внутренний атрибут
# нашего кода, поэтому обращение к нему в тестах оправдано.
# pylint: disable=protected-access

User = get_user_model()


class TopicHistoryAvailabilityTests(TestCase):
    """Проверки наличия менеджера истории и исторической таблицы."""

    def setUp(self):
        """Создаёт категорию для тем."""
        self.category = Category.objects.create(name="История")

    def test_topic_exposes_history_manager(self):
        """Модель ``Topic`` предоставляет менеджер ``history``."""
        self.assertTrue(hasattr(Topic, "history"))

    def test_historical_table_exists_after_migrations(self):
        """Историческая таблица модели создаётся миграциями."""
        topic = Topic.objects.create(
            title="Проверка таблицы", category=self.category
        )
        table_name = topic.history.model._meta.db_table
        with connection.cursor() as cursor:
            tables = connection.introspection.table_names(cursor)
        self.assertIn(table_name, tables)


class TopicHistoryCreationTests(TestCase):
    """Проверки записи истории при создании темы."""

    def setUp(self):
        """Создаёт категорию для тем."""
        self.category = Category.objects.create(name="Создание")

    def test_create_adds_single_history_entry(self):
        """Создание темы добавляет ровно одну запись истории."""
        topic = Topic.objects.create(
            title="Новая тема", category=self.category
        )
        self.assertEqual(topic.history.count(), 1)

    def test_create_history_entry_has_type_and_title(self):
        """Запись создания имеет тип ``+`` и совпадает по заголовку."""
        topic = Topic.objects.create(
            title="Исходная тема", category=self.category
        )
        latest = topic.history.first()
        self.assertEqual(latest.history_type, "+")
        self.assertEqual(latest.title, topic.title)

    def test_create_history_entry_has_date(self):
        """У записи истории заполнена дата изменения."""
        topic = Topic.objects.create(
            title="Тема с датой", category=self.category
        )
        self.assertIsNotNone(topic.history.first().history_date)


class TopicHistoryUpdateTests(TestCase):
    """Проверки записи истории при изменении темы."""

    def setUp(self):
        """Создаёт пользователя, категорию и тему."""
        self.user = User.objects.create_user(
            username="irina", password="irina12345"
        )
        self.category = Category.objects.create(name="Обновление")
        self.topic = Topic.objects.create(
            title="Старая тема", category=self.category
        )

    def test_title_update_appends_history_with_attribution(self):
        """Изменение заголовка добавляет версию с указанием автора."""
        self.topic.title = "Обновлённая тема"
        self.topic._history_user = self.user
        self.topic.save()
        self.assertEqual(self.topic.history.count(), 2)

    def test_title_update_history_values(self):
        """Новая версия хранит новый заголовок, старая — прежний."""
        self.topic.title = "Обновлённая тема"
        self.topic._history_user = self.user
        self.topic.save()
        history = self.topic.history.all()
        latest = history.first()
        previous = history[1]
        self.assertEqual(latest.title, "Обновлённая тема")
        self.assertEqual(previous.title, "Старая тема")

    def test_title_update_history_type_is_tilde(self):
        """Версия изменения имеет тип ``~``."""
        self.topic.title = "Обновлённая тема"
        self.topic._history_user = self.user
        self.topic.save()
        self.assertEqual(self.topic.history.first().history_type, "~")

    def test_title_update_history_user_attribution(self):
        """Версия изменения сохраняет пользователя из ``_history_user``."""
        self.topic.title = "Обновлённая тема"
        self.topic._history_user = self.user
        self.topic.save()
        self.assertEqual(self.topic.history.first().history_user, self.user)

    def test_is_closed_update_appends_history_with_old_and_new_values(self):
        """Изменение ``is_closed`` сохраняет старое и новое значение."""
        self.topic.is_closed = True
        self.topic._history_user = self.user
        self.topic.save()
        refreshed = Topic.objects.get(pk=self.topic.pk)
        history = refreshed.history.all()
        self.assertEqual(history.count(), 2)
        self.assertTrue(history.first().is_closed)
        self.assertFalse(history[1].is_closed)

    def test_save_without_request_does_not_crash(self):
        """Сохранение без запроса не падает при отсутствии middleware."""
        self.topic.title = "Без запроса"
        self.topic.save()
        self.assertEqual(self.topic.history.count(), 2)
        self.assertEqual(self.topic.history.first().title, "Без запроса")


class TopicAdminHistoryPageTests(TestCase):
    """Проверки страницы истории темы в административном сайте."""

    def setUp(self):
        """Создаёт суперпользователя, категорию и тему."""
        self.superuser = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin12345",
        )
        self.category = Category.objects.create(name="Админка")
        self.topic = Topic.objects.create(
            title="Тема для истории", category=self.category
        )

    def test_history_page_is_available(self):
        """Страница истории темы открывается с кодом 200."""
        self.client.force_login(self.superuser)
        response = self.client.get(
            f"/admin/forum/topic/{self.topic.pk}/history/"
        )
        self.assertEqual(response.status_code, 200)

    def test_history_page_contains_topic_title(self):
        """Страница истории содержит заголовок темы."""
        self.client.force_login(self.superuser)
        response = self.client.get(
            f"/admin/forum/topic/{self.topic.pk}/history/"
        )
        self.assertContains(response, self.topic.title)
