"""Корневая конфигурация URL проекта ``forum_project``.

Маршруты:
    * ``admin/`` — административная панель Django;
    * ``api/`` — REST API приложения ``forum``;
    * ``api-auth/`` — вход и выход для browsable API (сессионная аутентификация).
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("forum.urls")),
    path("api-auth/", include("rest_framework.urls")),
]
