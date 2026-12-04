"""Тесты четырёх способов фильтрации тем и сообщений (этап 11, вариант 18).

Проверяются четыре независимых способа фильтрации в REST API форума:

1. именованный параметр пути ``GET /api/topics/category/<category_id>/``
   (действие ``detail=False``) — публичная постраничная выдача тем одной
   категории, включая закрытые;
2. ``DjangoFilterBackend`` с набором ``TopicFilter`` на общем списке
   ``GET /api/topics/`` (параметры ``category``, ``pinned``, ``is_closed``);
3. ручной разбор ``request.query_params`` в действии
   ``GET /api/topics/by-query/`` (параметры ``open``, ``moderated``);
4. ограничение выборки по ``request.user`` для личных сообщений
   ``/api/posts/``.

Тесты написаны «сначала тест»: способы 1 и 3 на момент написания ещё не
реализованы, поэтому соответствующие классы падают с ответом ``404``.
Способы 2 и 4 уже работают и должны проходить.
"""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from forum.models import Category, Post, Topic

User = get_user_model()


class NamedPathFilterTests(APITestCase):
    """Проверки фильтра по категории через параметр пути.

    Ожидается действие ``GET /api/topics/category/<category_id>/``:
    публичное, постраничное, с темами одной категории (включая закрытые)
    и стабильным порядком по заголовку и идентификатору.
    """

    def setUp(self):
        """Создаёт две категории и темы с разными признаками."""
        self.category_main = Category.objects.create(name="Основная")
        self.category_extra = Category.objects.create(name="Дополнительная")

        self.main_open = Topic.objects.create(
            title="Альфа",
            category=self.category_main,
            is_closed=False,
        )
        self.main_closed = Topic.objects.create(
            title="Бета",
            category=self.category_main,
            is_closed=True,
        )
        self.main_pinned = Topic.objects.create(
            title="Гамма",
            category=self.category_main,
            pinned=True,
            is_closed=False,
        )
        self.extra_open = Topic.objects.create(
            title="Дельта",
            category=self.category_extra,
            is_closed=False,
        )

    def _url(self, category_id):
        """Возвращает адрес действия фильтра по идентификатору категории."""
        return f"/api/topics/category/{category_id}/"

    def _result_ids(self, response):
        """Возвращает множество идентификаторов тем из ответа списка."""
        return {item["id"] for item in response.data["results"]}

    def test_category_path_returns_200_with_pagination(self):
        """Параметр пути даёт 200 и ответ с ключами пагинации DRF."""
        response = self.client.get(self._url(self.category_main.pk))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_category_path_returns_only_topics_of_category_including_closed(
        self,
    ):
        """Возвращаются только темы категории, закрытые не исключаются."""
        response = self.client.get(self._url(self.category_main.pk))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.main_open.pk,
                self.main_closed.pk,
                self.main_pinned.pk,
            },
        )
        self.assertNotIn(self.extra_open.pk, self._result_ids(response))
        # закрытая тема категории должна присутствовать в выдаче
        self.assertIn(self.main_closed.pk, self._result_ids(response))

    def test_category_path_is_public_for_guest(self):
        """Действие доступно без аутентификации (гость получает 200)."""
        response = self.client.get(self._url(self.category_main.pk))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_category_path_ordered_by_title_then_id(self):
        """Порядок выдачи задаётся заголовком, затем идентификатором."""
        response = self.client.get(self._url(self.category_main.pk))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        actual = [
            (item["title"], item["id"]) for item in response.data["results"]
        ]
        expected = [
            (self.main_open.title, self.main_open.pk),
            (self.main_closed.title, self.main_closed.pk),
            (self.main_pinned.title, self.main_pinned.pk),
        ]
        expected.sort(key=lambda pair: (pair[0], pair[1]))
        self.assertEqual(actual, expected)

    def test_unknown_category_path_returns_200_empty(self):
        """Несуществующий идентификатор категории даёт 200 и пустую выдачу."""
        response = self.client.get(self._url(999999))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_non_numeric_category_path_returns_404(self):
        """Нечисловой идентификатор категории в пути даёт 404."""
        response = self.client.get("/api/topics/category/abc/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class FilterSetFilterTests(APITestCase):
    """Проверки фильтрации общим списком через ``django-filter``.

    Используется ``DjangoFilterBackend`` и набор ``TopicFilter`` на
    ``GET /api/topics/``: фильтры по категории, закреплению и признаку
    закрытия комбинируются пересечением.
    """

    def setUp(self):
        """Создаёт две категории и темы с разными признаками."""
        self.category_main = Category.objects.create(name="Основная")
        self.category_extra = Category.objects.create(name="Дополнительная")

        self.main_pinned = Topic.objects.create(
            title="Альфа",
            category=self.category_main,
            pinned=True,
            moderated=False,
            is_closed=False,
        )
        self.main_pinned_closed = Topic.objects.create(
            title="Бета",
            category=self.category_main,
            pinned=True,
            moderated=True,
            is_closed=True,
        )
        self.main_plain = Topic.objects.create(
            title="Гамма",
            category=self.category_main,
            pinned=False,
            moderated=False,
            is_closed=False,
        )
        self.extra_pinned = Topic.objects.create(
            title="Дельта",
            category=self.category_extra,
            pinned=True,
            moderated=True,
            is_closed=False,
        )
        self.extra_closed = Topic.objects.create(
            title="Эпсилон",
            category=self.category_extra,
            pinned=False,
            moderated=False,
            is_closed=True,
        )

    def _result_ids(self, response):
        """Возвращает множество идентификаторов тем из ответа списка."""
        return {item["id"] for item in response.data["results"]}

    def test_category_and_pinned_filters_intersect(self):
        """Фильтры ``category`` и ``pinned`` дают пересечение множеств."""
        response = self.client.get(
            "/api/topics/",
            {"category": self.category_main.pk, "pinned": "true"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.main_pinned.pk, self.main_pinned_closed.pk},
        )
        self.assertNotIn(self.extra_pinned.pk, self._result_ids(response))

    def test_category_filter_includes_closed_topics(self):
        """Фильтр ``category`` возвращает все темы категории с закрытыми."""
        response = self.client.get(
            "/api/topics/", {"category": self.category_main.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.main_pinned.pk,
                self.main_pinned_closed.pk,
                self.main_plain.pk,
            },
        )
        self.assertIn(self.main_pinned_closed.pk, self._result_ids(response))

    def test_is_closed_false_returns_only_open_topics(self):
        """Фильтр ``is_closed=false`` оставляет только открытые темы."""
        response = self.client.get("/api/topics/", {"is_closed": "false"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.main_pinned.pk, self.main_plain.pk, self.extra_pinned.pk},
        )
        self.assertNotIn(self.main_pinned_closed.pk, self._result_ids(response))
        self.assertNotIn(self.extra_closed.pk, self._result_ids(response))

    def test_filter_list_has_pagination_keys(self):
        """Ответ фильтрованного списка содержит ключи пагинации DRF."""
        response = self.client.get(
            "/api/topics/", {"category": self.category_main.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_unknown_category_filter_returns_empty_page(self):
        """Несуществующая категория в фильтре даёт 200 и пустую страницу."""
        response = self.client.get("/api/topics/", {"category": 999999})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])


class QueryParamsActionTests(APITestCase):
    """Проверки ручного разбора ``request.query_params`` в действии.

    Ожидается публичное постраничное действие
    ``GET /api/topics/by-query/`` с параметрами ``open`` и ``moderated``,
    комбинируемыми с ``category``; неизвестные параметры игнорируются,
    некорректный идентификатор категории даёт ``400``.
    """

    def setUp(self):
        """Создаёт две категории и темы с разными признаками."""
        self.category_main = Category.objects.create(name="Основная")
        self.category_extra = Category.objects.create(name="Дополнительная")

        self.main_open = Topic.objects.create(
            title="Альфа",
            category=self.category_main,
            is_closed=False,
            moderated=False,
        )
        self.main_closed = Topic.objects.create(
            title="Бета",
            category=self.category_main,
            is_closed=True,
            moderated=False,
        )
        self.main_moderated = Topic.objects.create(
            title="Гамма",
            category=self.category_main,
            is_closed=False,
            moderated=True,
        )
        self.extra_open = Topic.objects.create(
            title="Дельта",
            category=self.category_extra,
            is_closed=False,
            moderated=False,
        )
        self.extra_closed = Topic.objects.create(
            title="Эпсилон",
            category=self.category_extra,
            is_closed=True,
            moderated=False,
        )

    def _result_ids(self, response):
        """Возвращает множество идентификаторов тем из ответа списка."""
        return {item["id"] for item in response.data["results"]}

    def test_open_true_returns_only_open_topics_of_category(self):
        """``open=true`` возвращает только открытые темы указанной категории."""
        response = self.client.get(
            "/api/topics/by-query/",
            {"category": self.category_main.pk, "open": "true"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.main_open.pk, self.main_moderated.pk},
        )
        self.assertNotIn(self.main_closed.pk, self._result_ids(response))

    def test_without_open_returns_all_topics_of_category(self):
        """Без параметра ``open`` возвращаются все темы категории с закрытыми."""
        response = self.client.get(
            "/api/topics/by-query/", {"category": self.category_main.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.main_open.pk,
                self.main_closed.pk,
                self.main_moderated.pk,
            },
        )
        self.assertIn(self.main_closed.pk, self._result_ids(response))

    def test_open_false_returns_only_closed_topics(self):
        """``open=false`` возвращает только закрытые темы категории."""
        response = self.client.get(
            "/api/topics/by-query/",
            {"category": self.category_main.pk, "open": "false"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self._result_ids(response), {self.main_closed.pk})

    def test_moderated_true_returns_only_moderated_topics(self):
        """``moderated=true`` возвращает только модерируемые темы."""
        response = self.client.get(
            "/api/topics/by-query/", {"moderated": "true"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self._result_ids(response), {self.main_moderated.pk})

    def test_category_and_moderated_combine(self):
        """Параметры ``category`` и ``moderated`` комбинируются пересечением."""
        response = self.client.get(
            "/api/topics/by-query/",
            {"category": self.category_main.pk, "moderated": "true"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self._result_ids(response), {self.main_moderated.pk})

    def test_absent_params_return_all_topics(self):
        """Без параметров действие возвращает все темы."""
        response = self.client.get("/api/topics/by-query/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.main_open.pk,
                self.main_closed.pk,
                self.main_moderated.pk,
                self.extra_open.pk,
                self.extra_closed.pk,
            },
        )

    def test_unknown_params_are_ignored(self):
        """Неизвестные параметры не влияют на выдачу (возвращаются все темы)."""
        response = self.client.get(
            "/api/topics/by-query/", {"unknown": "value"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {
                self.main_open.pk,
                self.main_closed.pk,
                self.main_moderated.pk,
                self.extra_open.pk,
                self.extra_closed.pk,
            },
        )

    def test_action_is_public_for_guest(self):
        """Действие доступно без аутентификации и сохраняет фильтрацию."""
        response = self.client.get(
            "/api/topics/by-query/", {"category": self.category_extra.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self._result_ids(response),
            {self.extra_open.pk, self.extra_closed.pk},
        )

    def test_action_response_has_pagination_keys(self):
        """Ответ действия содержит ключи пагинации DRF."""
        response = self.client.get(
            "/api/topics/by-query/", {"category": self.category_main.pk}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_invalid_non_int_category_returns_400(self):
        """Нечисловой идентификатор категории даёт 400."""
        response = self.client.get(
            "/api/topics/by-query/", {"category": "abc"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class RequestUserFilterTests(APITestCase):
    """Проверки ограничения выборки по ``request.user`` для сообщений.

    ``GET /api/posts/`` возвращает только сообщения текущего пользователя,
    ``POST /api/posts/`` недоступен гостям, а анонимные запросы не меняют
    базу данных.
    """

    def setUp(self):
        """Создаёт двух пользователей, категорию, тему и их сообщения."""
        self.owner = User.objects.create_user(
            username="anna", password="anna12345"
        )
        self.other = User.objects.create_user(
            username="boris", password="boris12345"
        )
        self.category = Category.objects.create(name="Обсуждения")
        self.topic = Topic.objects.create(
            title="Общая тема", category=self.category, is_closed=False
        )
        self.owner_post = Post.objects.create(
            topic=self.topic, owner=self.owner, body="Сообщение Анны"
        )
        self.other_post = Post.objects.create(
            topic=self.topic, owner=self.other, body="Сообщение Бориса"
        )

    def test_authenticated_list_returns_only_own_posts(self):
        """Пользователь получает 200 и только собственные сообщения."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {item["id"] for item in response.data["results"]}
        self.assertEqual(ids, {self.owner_post.pk})
        self.assertNotIn(self.other_post.pk, ids)
        self.assertTrue(Post.objects.filter(pk=self.other_post.pk).exists())

    def test_list_has_pagination_keys_and_count(self):
        """Ответ списка содержит ключи пагинации и верный ``count``."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)
        self.assertEqual(response.data["count"], 1)

    def test_anonymous_list_returns_403(self):
        """Список сообщений без аутентификации возвращает 403."""
        response = self.client.get("/api/posts/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_create_returns_403_and_db_unchanged(self):
        """Анонимное создание сообщения даёт 403 и не меняет базу данных."""
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Анонимное сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Post.objects.count(), before)

    def test_authenticated_create_assigns_current_user(self):
        """Создание сообщения подставляет автора из ``request.user``."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Новое сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.owner, self.owner)
        self.assertEqual(response.data["owner"], self.owner.pk)
