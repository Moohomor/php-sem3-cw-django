"""Тесты административных сценариев работы сотрудника с темами (этап 9).

Проверяется, что настройки ``TopicAdmin`` поддерживают типовые сценарии
сотрудника: просмотр списка тем с числом сообщений, поиск по заголовку и
категории, фильтрацию по категории и признакам, а также редактирование
сообщений прямо на странице темы через встроенный inline-набор.

Часть проверок обращается к конфигурации административного класса
напрямую, другая часть запрашивает реальные страницы административного
сайта и анализирует HTML-ответа.
"""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase

from forum.admin import PostInline, TopicAdmin
from forum.models import Category, Post, Topic

User = get_user_model()


class TopicAdminConfigTests(TestCase):
    """Проверки конфигурации административного класса ``TopicAdmin``."""

    def setUp(self):
        """Создаёт категорию, тему и два сообщения в ней."""
        self.category = Category.objects.create(name="Учёба")
        self.topic = Topic.objects.create(
            title="Python и Django",
            category=self.category,
        )
        self.author = User.objects.create_user(
            username="author",
            password="author12345",
        )
        Post.objects.create(
            topic=self.topic,
            owner=self.author,
            body="Первое сообщение",
        )
        Post.objects.create(
            topic=self.topic,
            owner=self.author,
            body="Второе сообщение",
        )

    def _model_admin(self):
        """Возвращает экземпляр ``TopicAdmin``, связанный с сайтом админки."""
        return TopicAdmin(Topic, admin.site)

    def test_list_display_has_all_columns_and_computed_posts_count(self):
        """``list_display`` содержит нужные колонки и считает сообщения."""
        model_admin = self._model_admin()
        expected = (
            "id",
            "title",
            "category",
            "is_closed",
            "pinned",
            "moderated",
            "created_at",
            "posts_count",
        )
        self.assertEqual(tuple(model_admin.list_display), expected)
        self.assertEqual(model_admin.posts_count(self.topic), 2)

    def test_posts_count_column_has_russian_description_and_ordering(self):
        """Колонка сообщений имеет русское имя и сортировку по ``posts_total``."""
        method = TopicAdmin.posts_count
        self.assertEqual(getattr(method, "short_description"), "Сообщений")
        self.assertEqual(getattr(method, "admin_order_field"), "posts_total")

    def test_search_fields_cover_title_and_category(self):
        """Поиск охватывает заголовок темы и название категории."""
        model_admin = self._model_admin()
        self.assertIn("title", model_admin.search_fields)
        self.assertIn("category__name", model_admin.search_fields)

    def test_list_filter_covers_category_and_flags(self):
        """Фильтры списка включают категорию и признаки состояния."""
        model_admin = self._model_admin()
        for field in ("category", "is_closed", "pinned", "moderated"):
            with self.subTest(field=field):
                self.assertIn(field, model_admin.list_filter)

    def test_fieldsets_group_fields_and_make_created_at_readonly(self):
        """Поля сгруппированы в именованные наборы, дата создания read-only."""
        model_admin = self._model_admin()
        fieldsets = dict(model_admin.fieldsets)

        self.assertIn("Основное", fieldsets)
        self.assertIn("Состояние", fieldsets)

        main_fields = fieldsets["Основное"]["fields"]
        for field in ("title", "category"):
            with self.subTest(group="Основное", field=field):
                self.assertIn(field, main_fields)

        state_fields = fieldsets["Состояние"]["fields"]
        for field in ("is_closed", "pinned", "moderated"):
            with self.subTest(group="Состояние", field=field):
                self.assertIn(field, state_fields)

        self.assertIn("created_at", model_admin.readonly_fields)

    def test_post_inline_is_tabular_and_attached(self):
        """На странице темы подключён табличный inline для сообщений."""
        model_admin = self._model_admin()
        self.assertIn(PostInline, model_admin.inlines)
        self.assertTrue(issubclass(PostInline, admin.TabularInline))
        self.assertIs(PostInline.model, Post)


class AdminPageTests(TestCase):
    """Проверки страниц административного сайта для тем форума."""

    def setUp(self):
        """Создаёт администратора, категории, темы и сообщения."""
        self.superuser = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin12345",
        )
        self.client.force_login(self.superuser)

        self.study_category = Category.objects.create(name="Учёба")
        self.practice_category = Category.objects.create(name="Практика")

        self.python_topic = Topic.objects.create(
            title="Python и Django",
            category=self.study_category,
            is_closed=False,
        )
        self.closed_topic = Topic.objects.create(
            title="Закрытая тема",
            category=self.study_category,
            is_closed=True,
        )
        self.practice_topic = Topic.objects.create(
            title="Вопрос по ORM",
            category=self.practice_category,
            is_closed=False,
        )

        Post.objects.create(
            topic=self.python_topic,
            owner=self.superuser,
            body="Первый вопрос по Python",
        )
        Post.objects.create(
            topic=self.python_topic,
            owner=self.superuser,
            body="Второй вопрос по Python",
        )

    def _list_response(self, query=""):
        """Возвращает ответ списка тем с необязательной строкой запроса."""
        url = "/admin/forum/topic/"
        if query:
            url = f"{url}?{query}"
        return self.client.get(url)

    def test_list_page_shows_computed_posts_count(self):
        """Список тем показывает заголовок, категорию и число сообщений."""
        response = self._list_response()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Сообщений")
        self.assertContains(response, self.python_topic.title)
        self.assertContains(response, self.study_category.name)

        html = response.content.decode("utf-8")
        self.assertRegex(
            html,
            r'<td class="field-posts_count">\s*2\s*</td>',
        )

    def test_search_by_part_of_title(self):
        """Поиск ``?q=Python`` оставляет только подходящую тему."""
        response = self._list_response("q=Python")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.python_topic.title)
        self.assertNotContains(response, self.closed_topic.title)
        self.assertNotContains(response, self.practice_topic.title)

    def test_search_by_part_of_category_name(self):
        """Поиск по названию категории находит её темы."""
        response = self._list_response("q=Практика")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.practice_topic.title)
        self.assertNotContains(response, self.python_topic.title)
        self.assertNotContains(response, self.closed_topic.title)

    def test_filter_by_category(self):
        """Фильтр по категории оставляет только темы этой категории."""
        query = f"category__id__exact={self.practice_category.pk}"
        response = self._list_response(query)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.practice_topic.title)
        self.assertNotContains(response, self.python_topic.title)
        self.assertNotContains(response, self.closed_topic.title)

    def test_filter_by_closed_flag(self):
        """Фильтр ``is_closed`` оставляет только закрытые темы."""
        response = self._list_response("is_closed__exact=1")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.closed_topic.title)
        self.assertNotContains(response, self.python_topic.title)
        self.assertNotContains(response, self.practice_topic.title)

    def test_change_page_renders_fieldsets_and_inline(self):
        """Страница темы показывает наборы полей и inline сообщений."""
        response = self.client.get(
            f"/admin/forum/topic/{self.python_topic.pk}/change/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Основное")
        self.assertContains(response, "Состояние")
        self.assertContains(response, "Сообщения")
        self.assertContains(response, "Текст сообщения")

    def test_history_page_is_available(self):
        """Журнал изменений темы по-прежнему открывается с кодом 200."""
        response = self.client.get(
            f"/admin/forum/topic/{self.python_topic.pk}/history/"
        )
        self.assertEqual(response.status_code, 200)
