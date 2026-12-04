"""Тесты базовой регистрации моделей в административном сайте (этап 9.1).

Проверяется, что модели ``Category``, ``Topic`` и ``Post`` подключены
к стандартной админке Django и имеют настроенный ``list_display``.
"""

from django.contrib import admin
from django.test import TestCase

from forum.models import Category, Post, Topic


class AdminRegistrationTests(TestCase):
    """Проверки регистрации моделей форума в админке."""

    def test_models_are_registered(self):
        """Все три модели присутствуют в реестре административного сайта."""
        for model in (Category, Topic, Post):
            with self.subTest(model=model.__name__):
                self.assertTrue(admin.site.is_registered(model))

    def test_list_display_is_configured(self):
        """Для каждой модели задан непустой ``list_display``."""
        for model in (Category, Topic, Post):
            with self.subTest(model=model.__name__):
                model_admin = admin.site.get_model_admin(model)
                self.assertTrue(model_admin.list_display)
                self.assertEqual(model_admin.model, model)
