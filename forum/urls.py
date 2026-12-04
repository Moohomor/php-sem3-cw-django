"""Маршруты REST API приложения ``forum``.

Список ``urlpatterns`` подключается в корневой конфигурации по префиксу
``api/``. Маршруты регистрируются через ``DefaultRouter`` DRF; каталог
тем доступен по адресу ``/api/topics/``.
"""

from rest_framework.routers import DefaultRouter

from forum.views import TopicViewSet

router = DefaultRouter()
router.register("topics", TopicViewSet, basename="topic")

urlpatterns = router.urls
