"""Маршруты REST API приложения ``forum``.

Список ``urlpatterns`` подключается в корневой конфигурации по префиксу
``api/``. Маршруты регистрируются через ``DefaultRouter`` DRF; каталог
тем доступен по адресу ``/api/topics/``, а личные сообщения — по адресу
``/api/posts/``.
"""

from rest_framework.routers import DefaultRouter

from forum.views import PostViewSet, TopicViewSet

router = DefaultRouter()
router.register("topics", TopicViewSet, basename="topic")
router.register("posts", PostViewSet, basename="post")

urlpatterns = router.urls
