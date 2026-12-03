"""Тесты команды управления ``seed_demo`` (этап 1.1).

Проверяется создание демонстрационных пользователей, категорий, тем и
сообщений, точные флаги и даты, а также идемпотентность повторного запуска.
"""

from datetime import date

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from forum.models import Category, Post, Topic

User = get_user_model()

EXPECTED_CATEGORIES = {"Учёба", "Практика", "Обсуждения"}

# Поля: заголовок, категория, is_closed, pinned, дата, moderated.
EXPECTED_TOPICS = [
    ("Python для начинающих", "Учёба", False, True, date(2030, 1, 10), True),
    ("Python advanced", "Практика", False, False, date(2030, 2, 1), True),
    ("Django REST framework", "Практика", False, True, date(2030, 3, 5), False),
    ("Python и базы данных", "Учёба", True, False, date(2030, 1, 20), True),
    ("FastAPI или Django", "Практика", False, False, date(2030, 4, 1), True),
    ("Git для команды", "Учёба", False, False, date(2030, 2, 15), True),
    ("Тестирование API", "Практика", False, True, date(2030, 5, 1), True),
    ("Docker с нуля", "Практика", False, False, date(2030, 5, 10), False),
    ("SQLite или PostgreSQL", "Учёба", False, False, date(2030, 6, 1), True),
    ("Книги по Python", "Обсуждения", True, False, date(2030, 6, 10), True),
    (
        "Python в анализе данных",
        "Обсуждения",
        False,
        True,
        date(2030, 7, 1),
        True,
    ),
    ("Архив форума", "Обсуждения", True, False, date(2030, 8, 1), False),
]

EXPECTED_POSTS = [
    ("anna", "Python для начинающих", "Как установить Python?"),
    ("anna", "Python advanced", "Спасибо, помогло"),
    ("boris", "Python для начинающих", "Советую начать с основ"),
    ("boris", "Тестирование API", "Тесты экономят время"),
]


class SeedDemoCommandTests(TestCase):
    """Проверки начального заполнения базы командой ``seed_demo``."""

    def setUp(self):
        """Выполняет команду заполнения один раз."""
        call_command("seed_demo")

    def test_users_created(self):
        """Создаются ровно три пользователя с нужными именами и паролями."""
        self.assertEqual(User.objects.count(), 3)

        admin_user = User.objects.get(username="admin")
        self.assertTrue(admin_user.is_superuser)
        self.assertEqual(admin_user.email, "admin@example.com")
        self.assertEqual(admin_user.first_name, "Администратор")
        self.assertTrue(admin_user.check_password("admin12345"))

        anna = User.objects.get(username="anna")
        self.assertEqual(anna.first_name, "Анна")
        self.assertTrue(anna.check_password("anna12345"))

        boris = User.objects.get(username="boris")
        self.assertEqual(boris.first_name, "Борис")
        self.assertTrue(boris.check_password("boris12345"))

    def test_categories_created(self):
        """Создаются три демонстрационные категории с точными названиями."""
        self.assertEqual(Category.objects.count(), 3)
        self.assertEqual(
            set(Category.objects.values_list("name", flat=True)),
            EXPECTED_CATEGORIES,
        )

    def test_topics_created_with_exact_flags_and_dates(self):
        """Создаются 12 тем с точными категориями, флагами и датами."""
        self.assertEqual(Topic.objects.count(), 12)
        for title, category_name, is_closed, pinned, created_date, moderated in (
            EXPECTED_TOPICS
        ):
            with self.subTest(title=title):
                topic = Topic.objects.get(title=title)
                self.assertEqual(topic.category.name, category_name)
                self.assertEqual(topic.is_closed, is_closed)
                self.assertEqual(topic.pinned, pinned)
                self.assertEqual(topic.moderated, moderated)
                self.assertEqual(
                    timezone.localtime(topic.created_at).date(), created_date
                )

    def test_posts_created(self):
        """Создаются ровно четыре сообщения с верными авторами и текстом."""
        self.assertEqual(Post.objects.count(), 4)
        for username, topic_title, body in EXPECTED_POSTS:
            with self.subTest(username=username, topic=topic_title):
                post = Post.objects.get(
                    owner__username=username,
                    topic__title=topic_title,
                    body=body,
                )
                self.assertEqual(post.topic.title, topic_title)

    def test_second_run_is_idempotent(self):
        """Повторный запуск не дублирует данные и сохраняет пароли."""
        call_command("seed_demo")

        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Category.objects.count(), 3)
        self.assertEqual(Topic.objects.count(), 12)
        self.assertEqual(Post.objects.count(), 4)

        self.assertTrue(
            User.objects.get(username="admin").check_password("admin12345")
        )
        self.assertTrue(
            User.objects.get(username="anna").check_password("anna12345")
        )
        self.assertTrue(
            User.objects.get(username="boris").check_password("boris12345")
        )
