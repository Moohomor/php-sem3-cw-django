"""Команда управления ``seed_demo`` для начального заполнения форума.

Команда создаёт демонстрационных пользователей, категории, темы и
сообщения. Повторный запуск не дублирует данные и обновляет пароли
демонстрационных учётных записей.
"""

from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from forum.models import Category, Post, Topic

User = get_user_model()

# Демонстрационные пользователи: имя, пароль, имя, фамилия, email,
# признак суперпользователя и признак персонала.
DEMO_USERS = [
    (
        "admin",
        "admin12345",
        "Администратор",
        "Админов",
        "admin@example.com",
        True,
        True,
    ),
    ("anna", "anna12345", "Анна", "Аннова", "anna@example.com", False, False),
    ("boris", "boris12345", "Борис", "Борисов", "boris@example.com", False, False),
]

DEMO_CATEGORIES = ["Учёба", "Практика", "Обсуждения"]

# Демонстрационные темы: заголовок, категория, is_closed, pinned,
# дата создания, moderated.
DEMO_TOPICS = [
    ("Python для начинающих", "Учёба", False, True, datetime(2030, 1, 10), True),
    ("Python advanced", "Практика", False, False, datetime(2030, 2, 1), True),
    (
        "Django REST framework",
        "Практика",
        False,
        True,
        datetime(2030, 3, 5),
        False,
    ),
    ("Python и базы данных", "Учёба", True, False, datetime(2030, 1, 20), True),
    ("FastAPI или Django", "Практика", False, False, datetime(2030, 4, 1), True),
    ("Git для команды", "Учёба", False, False, datetime(2030, 2, 15), True),
    ("Тестирование API", "Практика", False, True, datetime(2030, 5, 1), True),
    ("Docker с нуля", "Практика", False, False, datetime(2030, 5, 10), False),
    (
        "SQLite или PostgreSQL",
        "Учёба",
        False,
        False,
        datetime(2030, 6, 1),
        True,
    ),
    ("Книги по Python", "Обсуждения", True, False, datetime(2030, 6, 10), True),
    (
        "Python в анализе данных",
        "Обсуждения",
        False,
        True,
        datetime(2030, 7, 1),
        True,
    ),
    ("Архив форума", "Обсуждения", True, False, datetime(2030, 8, 1), False),
]

# Демонстрационные сообщения: автор, заголовок темы, текст.
DEMO_POSTS = [
    ("anna", "Python для начинающих", "Как установить Python?"),
    ("anna", "Python advanced", "Спасибо, помогло"),
    ("boris", "Python для начинающих", "Советую начать с основ"),
    ("boris", "Тестирование API", "Тесты экономят время"),
]


class Command(BaseCommand):
    """Заполняет базу демонстрационными данными форума."""

    help = "Создаёт демонстрационных пользователей, категории, темы и сообщения."

    def handle(self, *args, **options):
        """Выполняет идемпотентное заполнение базы демонстрационными данными."""
        users = self._seed_users()
        categories = self._seed_categories()
        topics = self._seed_topics(categories)
        posts = self._seed_posts(users, topics)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Демонстрационные данные готовы."))
        self.stdout.write(f"Пользователей: {len(users)}")
        self.stdout.write(f"Категорий: {len(categories)}")
        self.stdout.write(f"Тем: {len(topics)}")
        self.stdout.write(f"Сообщений: {len(posts)}")
        self.stdout.write("")
        self.stdout.write("Учётные данные:")
        for username, password, *_ in DEMO_USERS:
            self.stdout.write(f"  {username} / {password}")

    def _seed_users(self):
        """Создаёт или обновляет демонстрационных пользователей."""
        users = {}
        for (
            username,
            password,
            first_name,
            last_name,
            email,
            is_superuser,
            is_staff,
        ) in DEMO_USERS:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                    "is_superuser": is_superuser,
                    "is_staff": is_staff,
                },
            )
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.is_superuser = is_superuser
            user.is_staff = is_staff
            user.set_password(password)
            user.save()
            users[username] = user
        return users

    def _seed_categories(self):
        """Создаёт или возвращает демонстрационные категории."""
        categories = {}
        for name in DEMO_CATEGORIES:
            category, _ = Category.objects.get_or_create(name=name)
            categories[name] = category
        return categories

    def _seed_topics(self, categories):
        """Создаёт или возвращает демонстрационные темы с точными датами."""
        topics = {}
        for (
            title,
            category_name,
            is_closed,
            pinned,
            created_at,
            moderated,
        ) in DEMO_TOPICS:
            topic, _ = Topic.objects.get_or_create(
                title=title,
                defaults={
                    "category": categories[category_name],
                    "is_closed": is_closed,
                    "pinned": pinned,
                    "moderated": moderated,
                },
            )
            aware_created_at = timezone.make_aware(created_at)
            Topic.objects.filter(pk=topic.pk).update(
                created_at=aware_created_at
            )
            topic.refresh_from_db()
            topics[title] = topic
        return topics

    def _seed_posts(self, users, topics):
        """Создаёт или возвращает демонстрационные сообщения."""
        posts = []
        for username, topic_title, body in DEMO_POSTS:
            post, _ = Post.objects.get_or_create(
                owner=users[username],
                topic=topics[topic_title],
                body=body,
            )
            posts.append(post)
        return posts
