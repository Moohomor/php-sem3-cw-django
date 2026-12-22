# Отчёт по курсовой работе: онлайн-форум на Django

- **Тема:** онлайн-форум — REST API серверной части веб-приложения на Django 5.2 и Django REST Framework.
- **Вариант:** 18 («Онлайн-форум»).
- **Желаемая оценка:** 5 (выполнены пункты 1–17 задания).
- **Репозиторий:** `https://github.com/Moohomor/php-sem3-cw-django`.

Отчёт построен по разделу «Что должно быть в отчёте» задания: сначала описание предметной области, затем описание каждого пункта по точным номерам и названиям из PDF с тремя подразделами («Что реализовано», «Где смотреть в коде», «Как повторить»). Все числа и идентификаторы относятся к чистой базе, созданной командой `seed_demo` (см. [13-чек-лист, Шаг 0](13-acceptance-checklist.md#шаг-0-чистая-база-и-запуск-делается-один-раз-перед-всеми-проверками)).

---

## 1. Предметная область

**Кто пользуется сервисом и какие задачи решает.**

| Роль | Кто это | Что видит | Что меняет |
|------|---------|-----------|------------|
| Гость | неавторизованный посетитель | каталог тем `GET /api/topics/`, карточку темы `GET /api/topics/{id}/`, закреплённые темы `GET /api/topics/pinned/`, поиск и фильтры | ничего: каталог `read-only`, любые POST/PUT/PATCH/DELETE дают `405` |
| Участник | вошедший пользователь (`anna`, `boris`) | каталог плюс **только свои** сообщения `GET /api/posts/` | создаёт сообщение (`POST /api/posts/` или `POST /api/topics/{id}/create-posts/`) и удаляет своё (`DELETE /api/posts/{id}/`); чужое удаление даёт `404` |
| Администратор (сотрудник-модератор) | `admin`, `is_staff=True`, `is_superuser=True` | всё через `/admin/`: темы, категории, сообщения, историю, XLSX-выгрузки | управляет каталогом: флаги `is_closed`, `pinned`, `moderated`, категория, сообщения inline; выгружает отчёты |

Гость находит обсуждение в категории и читает его; участник после входа оставляет сообщение; сотрудник модерирует темы и готовит выгрузки.

**Два конкретных случая.**

1. **Нормальное действие.** Участник `anna` пишет в открытую тему 1 «Python для начинающих» (`is_closed=false`, категория «Учёба»): `POST /api/posts/` с телом `{"topic": 1, "body": "  Привет  "}` возвращает `201 Created`; в БД появляется сообщение с `owner=anna` (id 2), текст сохраняется обрезанным — `"Привет"`.
2. **Отказ по правилу предметной области.** Та же участница пытается написать в закрытую тему 4 «Python и базы данных» (`is_closed=true`) — `POST /api/posts/` с `{"topic": 4, "body": "Попытка"}` возвращает `400 Bad Request` с ключом `topic` и текстом «Тема закрыта: новые сообщения запрещены.». Новых строк нет, старые сообщения остаются, а карточка темы по-прежнему отдаётся с `200` (закрытие запрещает писать, а не читать). Аналогично отвергаются текст из одних пробелов и текст длиннее 2000 символов — уже под ключом `body`.

**Схема сущностей.**

```mermaid
erDiagram
    CATEGORY ||--o{ TOPIC : "одна категория — много тем (related_name=topics)"
    TOPIC ||--o{ POST : "одна тема — много сообщений (related_name=posts)"
    USER ||--o{ POST : "один автор — много сообщений (related_name=forum_posts)"

    CATEGORY {
        BigAutoField id PK
        CharField name "unique, max_length=100"
    }
    TOPIC {
        BigAutoField id PK
        CharField title "max_length=200"
        BigAutoField category_id FK
        BooleanField is_closed "default False"
        BooleanField pinned "default False"
        BooleanField moderated "default False"
        DateTimeField created_at "auto_now_add"
    }
    POST {
        BigAutoField id PK
        BigAutoField topic_id FK
        BigAutoField owner_id FK
        TextField body "max_length=2000"
    }
    USER {
        BigAutoField id PK
        CharField username
    }
```

**Как связи позволяют выполнить оба сценария.** У темы ровно одна категория (`Topic.category` — `ForeignKey`, не `ManyToManyField`), поэтому фильтр `?category=N` однозначен: тема 4 входит в «Учёбу» независимо от флага `is_closed`. Сообщение хранит две ссылки — `topic_id` и `owner_id` (через `settings.AUTH_USER_MODEL`), поэтому сценарий «участник пишет в открытую тему» — это просто `INSERT` строки `Post` с `topic_id=1` и `owner_id=anna`; сервер берёт автора из `request.user`, а не из тела. Проверка `is_closed` живёт на теме, поэтому при закрытии темы 4 новый `Post` не создаётся, а уже созданные строки остаются привязаны к той же теме.

`on_delete` зафиксирован в `forum/models.py`: `Category → Topic` и `Topic → Post` используют `PROTECT` — категорию с темами и тему с сообщениями нельзя удалить случайно (`ProtectedError`); `User → Post` использует `CASCADE` — при удалении учётной записи удаляются её сообщения, «осиротевших» записей не остаётся. Перенос темы из категории в категорию — это `UPDATE topic.category_id`: `PROTECT` запрещает удаление, но не переназначение, и `Post.topic_id` при этом не меняется (это контрольный вопрос защиты).

---

## 2. Описание каждого пункта задания

### 1.1. Создать модели и применить миграции

**Что реализовано.** Три связанные модели варианта 18: `Category(name)`, `Topic(title, category, is_closed, pinned, created_at, moderated)` и `Post(topic, owner, body)` плюс историческая модель `HistoricalTopic`. Две миграции (`0001_initial`, `0002_historicaltopic`) накатываются на SQLite. Решение: иерархия каталога защищена `on_delete=PROTECT`, а сообщения пользователя — `CASCADE`, поэтому случайное удаление категории/темы не уничтожает историю обсуждений.

**Где смотреть в коде.** `forum/models.py` — классы `Category`, `Topic`, `Post`, `Meta.ordering`, `CheckConstraint post_body_not_blank`, `HistoricalRecords()`; `forum/migrations/0001_initial.py` и `forum/migrations/0002_historicaltopic.py` — схема БД; `forum/management/commands/seed_demo.py` (`Command`, `DEMO_CATEGORIES`, `DEMO_TOPICS`, `DEMO_POSTS`) — тестовые данные; `forum/tests/test_models.py` — `CategoryModelTests`, `TopicModelTests`, `PostModelTests`, `DeletionBehaviourTests`.

**Как повторить.** Исходные данные: чистая база. Роль: любая (команды в терминале).

```bash
rm -f db.sqlite3
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py showmigrations forum
.venv/bin/python manage.py shell -c "from forum.models import Category, Topic, Post; print(Category.objects.count(), Topic.objects.count(), Post.objects.count())"
```

Ожидаемо: `[X] 0001_initial`, `[X] 0002_historicaltopic`; `seed_demo` печатает «Пользователей: 3 / Категорий: 3 / Тем: 12 / Сообщений: 4»; последняя команда выводит `3 12 4`.

### 1.2. Сделать каталог доступным для просмотра без входа

**Что реализовано.** Список и карточка тем открыты без авторизации: `GET /api/topics/` (200, пагинация, фильтры, поиск) и `GET /api/topics/1/` (200); неизвестный id даёт 404, а попытка изменить каталог — 405. Решение: `TopicViewSet` наследует `ReadOnlyModelViewSet`, а `TopicSerializer` объявляет `read_only_fields = fields`, поэтому даже авторизованный участник не может изменить тему через API.

**Где смотреть в коде.** `forum/views.py` — `TopicViewSet` (`queryset = Topic.objects.select_related("category")`, `permission_classes = [AllowAny]`, `get_queryset`/`list`/`retrieve` через миксины); `forum/serializers.py` — `TopicSerializer` и производное поле `category_name = serializers.CharField(source="category.name", read_only=True)`; `forum/urls.py` — `DefaultRouter`, `router.register("topics", TopicViewSet, basename="topic")`; `forum_project/urls.py` — префикс `api/`; `forum/tests/test_catalog_api.py` — `TopicListReadTests`, `TopicDetailReadTests`, `TopicListReadOnlyTests`, `TopicDetailReadOnlyTests`.

**Как повторить.** Исходные данные: база после `seed_demo` (12 тем). Роль: гость (запросы без `-u`).

```bash
curl -i http://127.0.0.1:8000/api/topics/
curl http://127.0.0.1:8000/api/topics/1/
curl -i http://127.0.0.1:8000/api/topics/999/
curl -i -X POST -H "Content-Type: application/json" -d '{"title":"Новая тема"}' http://127.0.0.1:8000/api/topics/
```

Ожидаемо: `200` с ключами `count/next/previous/results`, `count: 12`, 10 тем на первой странице; карточка темы 1 с `"title": "Python для начинающих"`, `"category_name": "Учёба"`, `"pinned": true`; `404` для id 999; `405 Method Not Allowed` на POST.

### 1.3. Показывать каждому пользователю только его записи

**Что реализовано.** Личные сообщения доступны только вошедшим: `POST /api/posts/` создаёт сообщение с автором из `request.user`, `GET /api/posts/` отдаёт только свои записи, `DELETE /api/posts/{id}/` удаляет свою; чужая запись «не существует» и даёт `404`. Решение: фильтрация прямо в `PostViewSet.get_queryset()` по `owner=self.request.user` — это и защита от утечки, и единая точка для списка и удаления.

**Где смотреть в коде.** `forum/views.py` — `PostViewSet(ListModelMixin, CreateModelMixin, DestroyModelMixin, GenericViewSet)`, `permission_classes = [IsAuthenticated]`, `get_queryset()`, `perform_create()`; `forum/serializers.py` — `PostSerializer` (`owner` в `read_only_fields`, поля `topic_title` и `owner_username`); `forum/models.py` — `Post.owner` (`related_name="forum_posts"`); `forum/tests/test_personal_posts_api.py` — `PostCreateTests`, `PostListTests`, `PostDeleteTests`.

**Как повторить.** Исходные данные: 4 сообщения (anna: id 1, 2; boris: id 3, 4). Роль: `anna / anna12345` и `boris / boris12345`.

```bash
curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "  Привет  "}' http://127.0.0.1:8000/api/posts/
curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/
curl -i -u anna:anna12345 -X DELETE http://127.0.0.1:8000/api/posts/2/
curl -i -u boris:boris12345 -X DELETE http://127.0.0.1:8000/api/posts/1/
curl -i -X POST -H "Content-Type: application/json" -d '{"topic":1,"body":"anon"}' http://127.0.0.1:8000/api/posts/
```

Ожидаемо: `201` с `"body": "Привет"` и `"owner": 2` (пробелы обрезаны, поданный клиентом `owner` игнорируется); `200` со своими id 1, 2; `204` при удалении своего; `404 {"detail": "No Post matches the given query."}` при попытке boris удалить сообщение anna; `403` без входа.

### 2.1. Валидация

**Что реализовано.** Писать можно только в открытую тему: `topic=1` даёт `201`, а `topic=4` (закрытая) — `400` под ключом `topic`. Решение: проверка лежит в `PostSerializer.validate_topic`, а не во вьюсете, поэтому автоматически действует и для `/api/posts/`, и для `/api/topics/{id}/create-posts/`; карточка закрытой темы остаётся читаемой.

**Где смотреть в коде.** `forum/serializers.py` — `PostSerializer.validate_topic`; `forum/models.py` — `Topic.is_closed`; `forum/views.py` — `PostViewSet.create`/`perform_create` и `TopicViewSet.create_posts` (общий сериализатор); `forum/tests/test_business_rules.py` — `RuleOneOpenTopicTests` (`test_post_in_closed_topic_returns_400_under_topic`, `test_closed_topic_attempt_preserves_existing_rows`); `forum/tests/test_personal_posts_api.py` — `test_closed_topic_returns_400_without_extra_row`.

**Как повторить.** Исходные данные: тема 1 открыта, тема 4 закрыта; 4 сообщения в базе. Роль: `anna`.

```bash
curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "Сообщение в открытую тему"}' http://127.0.0.1:8000/api/posts/
curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 4, "body": "Попытка в закрытую тему"}' http://127.0.0.1:8000/api/posts/
curl -i http://127.0.0.1:8000/api/topics/4/
```

Ожидаемо: `201`; `400 {"topic": ["Тема закрыта: новые сообщения запрещены."]}` без новой записи; `GET /api/topics/4/` — `200` с `"is_closed": true`.

### 2.2. Автоматические тесты

**Что реализовано.** Четыре именованных сценария через тестовый клиент DRF закрывают критерий приёмки: корректный POST → 201 и владелец; нарушение правила → 400 без лишней строки; POST без входа → 403 и БД неизменна; список первого пользователя → 200 только его записи, обе строки остаются. Решение: `APITestCase` создаёт отдельную тестовую БД и откатывает каждый тест, поэтому рабочий `db.sqlite3` не трогается и `runserver` не нужен.

**Где смотреть в коде.** `forum/tests/test_personal_posts_api.py` — классы `PostCreateTests` и `PostListTests` с четырьмя тестами; `forum/tests/test_business_rules.py` — расширенные проверки тех же правил; `docs/10-testing.md` — карта тестов (191 тест).

**Как повторить.** Исходные данные: создаются внутри `setUp` теста; роль задаётся через `self.client.force_authenticate(user=...)`. Команды:

```bash
.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_valid_create_returns_201_and_owner
.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_closed_topic_returns_400_without_extra_row
.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_anonymous_post_returns_403_and_db_unchanged
.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostListTests.test_user_sees_only_own_posts
```

Ожидаемо (каждая команда): `Ran 1 test ... OK`. Внутри проверяется: `status == 201`, `Post.objects.count() == before + 1`, `post.owner == user`; либо `status == 400`, ключ `topic`, счётчик не вырос; либо `status == 403`, счётчик прежний; либо `ids == [first_post.pk]` при `Post.objects.count() == 2`. Весь набор: `.venv/bin/python manage.py test` → `Ran 191 tests ... OK`.

### 3. Разбить список на страницы

**Что реализовано.** Каталог отдаётся страницами по 10 объектов с ключами `count/next/previous/results`; на seed-базе 12 тем дают 10 + 2, в тестах намеренно создано 11 → 10 + 1. Решение: `page_size_query_param = None` не даёт клиенту изменить размер страницы, а `Meta.ordering = ["title", "id"]` гарантирует стабильный порядок (дубли заголовков различаются id).

**Где смотреть в коде.** `forum/pagination.py` — `StandardResultsSetPagination` (`page_size = 10`, `max_page_size = 100`, `page_size_query_param = None`); `forum_project/settings.py` — `REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]` и `PAGE_SIZE = 10`; `forum/models.py` — `Topic.Meta.ordering`; `forum/tests/test_pagination.py` — `test_count_reports_total_number_of_topics`, `test_first_page_has_exactly_ten_results`, `test_second_page_has_exactly_one_result`, `test_pages_do_not_repeat_topics`, `test_ids_are_unique_and_sorted`.

**Как повторить.** Исходные данные: 12 тем. Роль: гость.

```bash
curl http://127.0.0.1:8000/api/topics/
curl http://127.0.0.1:8000/api/topics/?page=2
curl -i http://127.0.0.1:8000/api/topics/?page=3
.venv/bin/python manage.py test forum.tests.test_pagination
```

Ожидаемо: `count: 12`, первая страница — id `3, 8, 5, 6, 2, 11, 1, 4, 9, 12` и не-null `next`; вторая — id `10, 7` с не-null `previous`; `?page=3` → `404`; тесты → `Ran 10 tests ... OK`.

### 4. Добавить пять фильтров из варианта

**Что реализовано.** Пять независимых фильтров `category`, `pinned`, `since`, `moderated`, `is_closed` комбинируются по «И»; нет совпадений — `200` с пустым `results`. Решение: `since` объявлен как `DateFilter(field_name="created_at", lookup_expr="date__gte")`, то есть сравнивается **дата** включительно, а `category` не накладывает условие на `is_closed` — закрытые темы тоже попадают в категорию.

**Где смотреть в коде.** `forum/filters.py` — `TopicFilter` (пять полей и `Meta.fields`); `forum/views.py` — `filter_backends = [DjangoFilterBackend, filters.SearchFilter]` и `filterset_class = TopicFilter`; `forum/models.py` — `Topic.created_at`; `forum/tests/test_topic_filters.py` (7 тестов), `forum/tests/test_filter_ways.py` (`FilterSetFilterTests`). Подробности — [04-filtering-and-q.md, §1](04-filtering-and-q.md#1-пять-фильтров-topicfilter).

**Как повторить.** Исходные данные: 12 тем 2030 года. Роль: гость.

```bash
curl "http://127.0.0.1:8000/api/topics/?category=2"
curl "http://127.0.0.1:8000/api/topics/?pinned=true"
curl "http://127.0.0.1:8000/api/topics/?since=2030-06-01"
curl "http://127.0.0.1:8000/api/topics/?moderated=true"
curl "http://127.0.0.1:8000/api/topics/?is_closed=false"
curl "http://127.0.0.1:8000/api/topics/?category=2&pinned=true"
curl "http://127.0.0.1:8000/api/topics/?category=999"
```

Ожидаемо (порядок по заголовку): `category=2` → count 5, id `3, 8, 5, 2, 7`; `pinned=true` → 4, id `3, 11, 1, 7`; `since=2030-06-01` → 4, id `11, 9, 12, 10`; `moderated=true` → 9; `is_closed=false` → 9; комбинация `category=2&pinned=true` → count 2, id `3, 7`; `category=999` → `200` и `count: 0`.

### 5. Добавить поиск по части текста

**Что реализовано.** `SearchFilter` ищет по подстроке заголовка без учёта регистра: `?search=python` находит 5 тем (id 1, 2, 4, 10, 11). Решение: `search_fields = ["title"]` — категории в поиск не входят, поэтому `?search=Практика` возвращает пустой результат, что специально проверяется тестом.

**Где смотреть в коде.** `forum/views.py` — `TopicViewSet.search_fields = ["title"]` и `filter_backends` с `rest_framework.filters.SearchFilter`; `forum/tests/test_search.py` (6 тестов, в том числе `test_search_is_case_insensitive`, `test_search_matches_title_only`, `test_search_python_finds_python_topics`); `forum/tests/test_topic_filters.py` — совместная работа фильтра и поиска.

**Как повторить.** Исходные данные: seed-база. Роль: гость.

```bash
curl "http://127.0.0.1:8000/api/topics/?search=python"
curl "http://127.0.0.1:8000/api/topics/?search=PYTHON"
curl "http://127.0.0.1:8000/api/topics/?search=Практика"
.venv/bin/python manage.py test forum.tests.test_search
```

Ожидаемо: первые два запроса — `count: 5`, id `1, 2, 4, 10, 11`; третий — `200`, `count: 0`; тесты — `Ran 6 tests ... OK`.

### 6. Реализовать одно действие через @action

**Что реализовано.** Для варианта 18 выбрано публичное действие `GET /api/topics/pinned/` (`detail=False`): возвращает закреплённые темы (id 1, 3, 7, 11) с пагинацией, сохраняя фильтры и поиск; закрытые закреплённые темы не отсекаются. Решение: общий помощник `_paginated_topics` используется всеми действиями, поэтому форма ответа совпадает со списком. Второе действие варианта — `create_posts` — также реализовано и разобрано в п. 13; оба действия используют `get_permissions`, а `create_posts` требует входа.

**Где смотреть в коде.** `forum/views.py` — `TopicViewSet.pinned` (`@action(detail=False, methods=["get"])`, `self.filter_queryset(self.get_queryset()).filter(pinned=True)`), `_paginated_topics`, `get_permissions`; `forum/urls.py` — маршруты генерируются `DefaultRouter` (`topic-pinned`); `forum/tests/test_topic_actions.py` — `PinnedActionTests` (`test_guest_gets_pinned_list_with_200`, `test_pinned_list_contains_only_pinned_topics`, `test_closed_pinned_topic_is_included`, `test_pinned_list_ordered_by_title_then_id`); `forum/tests/test_business_rules.py` — `SharedRulesTests`.

**Как повторить.** Исходные данные: закреплены темы 1, 3, 7, 11. Роль: гость (для `pinned`) и `anna` (для второго действия).

```bash
curl http://127.0.0.1:8000/api/topics/pinned/
curl "http://127.0.0.1:8000/api/topics/pinned/?search=python"
curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "Через действие"}' http://127.0.0.1:8000/api/topics/1/create-posts/
```

Ожидаемо: `200`, `count: 4`, порядок по заголовку — id `3, 11, 1, 7`; с поиском — `count: 2`, id `11, 1`; POST в тему 1 — `201`, `"topic": 1`, `"owner": 2`, `"owner_username": "anna"`.

### 7. Сделать сохранение истории изменений

**Что реализовано.** Изменение темы сохраняется в отдельной таблице `django-simple-history`: у «Python для начинающих» (id 1) после смены заголовка на «Python для новичков» страница `/admin/forum/topic/1/history/` показывает обе версии («Создано» и «Изменено»), а в колонке изменений — `Заголовок: Python для начинающих → Python для новичков`, автор — `admin`. Решение: `HistoryRequestMiddleware` подставляет текущего пользователя в `_history_user`, поэтому в журнале виден «Changed by», а не `None`.

**Где смотреть в коде.** `forum/models.py` — `Topic.history = HistoricalRecords()`; `forum/migrations/0002_historicaltopic.py` — таблица `forum_historicaltopic` (`history_id`, `history_date`, `history_type`, `history_user`); `forum/admin.py` — `TopicAdmin(ExportMixin, SimpleHistoryAdmin)`; `forum_project/settings.py` — `simple_history` в `INSTALLED_APPS` и `HistoryRequestMiddleware` в конце `MIDDLEWARE`; `forum/tests/test_history.py` — `TopicHistoryUpdateTests.test_title_update_history_values`, `test_title_update_history_user_attribution`, `TopicAdminHistoryPageTests.test_history_page_is_available` (13 тестов).

**Как повторить.** Исходные данные: **чистая база после `migrate` и `seed_demo`** (в ней у каждой темы одна запись истории создания). Роль: `admin / admin12345` (персонал). Шаги:

1. Войти в `http://127.0.0.1:8000/admin/`, открыть **Темы** → «Python для начинающих» → **Изменить**.
2. Заменить **Заголовок** на `Python для новичков`, нажать **Сохранить**.
3. Открыть `http://127.0.0.1:8000/admin/forum/topic/1/history/`.

Ожидаемо: две строки журнала — «Создано» и «Изменено», `Changed by = admin`, строка `Заголовок: Python для начинающих → Python для новичков`. ORM-проверка:

```bash
.venv/bin/python manage.py shell -c "from forum.models import Topic; t=Topic.objects.get(pk=1); print(t.history.count(), t.history.first().title, t.history.all()[1].title)"
# ➜ 2 Python для новичков Python для начинающих
```

Проверено на изолированной чистой базе: страница истории отдаёт `200`, запись изменения имеет `history_type='~'` и `history_user=admin`.

### 8. Сделать выгрузку данных из админки в Excel

**Что реализовано.** `django-import-export` выгружает темы в XLSX с семью русскоязычными колонками: `ID | Категория | Заголовок темы | Дата создания | Статус | Закреплена | Модерация`. Решение: `dehydrate_*`-методы превращают id категории в название, дату — в `ДД.ММ.ГГГГ ЧЧ:ММ`, а булевы флаги — в слова; встроенный экспорт ограничен форматом XLSX (`formats = [base_formats.XLSX]`).

**Где смотреть в коде.** `forum/resources.py` — `TopicExportResource` и его поля/методы; `forum/admin.py` — `TopicAdmin` (`ExportMixin`, `resource_class`, `formats`, действия `export_all_topics_xlsx` и `export_pinned_topics_xlsx`); `forum/tests/test_export.py` (16 тестов) — `TopicExportResourceTests`, `AdminExportActionTests`; готовые файлы — `docs/examples/topics_all.xlsx` и `docs/examples/topics_pinned.xlsx`, описание — `docs/examples/README.md`.

**Как повторить.** Исходные данные: seed-база (12 тем). Роль: `admin`.

1. Открыть `/admin/forum/topic/`, поставить галочку (без неё Django не выполнит действие).
2. Выбрать «Скачать XLSX: все темы» → **Выполнить** → `forum_topics_all.xlsx` (12 строк данных).
3. Повторить с «Скачать XLSX: закреплённые темы» → `forum_topics_pinned.xlsx` (4 строки: id 1, 3, 7, 11).

Ожидаемо: 7 колонок в обоих файлах; первая строка `1 | Учёба | Python для начинающих | 09.01.2030 21:00 | Открыта | Да | Прошла`. Дата сдвинута на −3 ч относительно московской, так как SQLite хранит UTC (это не ошибка). Проверить эталон можно так:

```bash
.venv/bin/python -c "from openpyxl import load_workbook; [print(p, len(list(load_workbook(p, read_only=True).active.values))-1) for p in ('docs/examples/topics_all.xlsx','docs/examples/topics_pinned.xlsx')]"
# ➜ docs/examples/topics_all.xlsx 12 / docs/examples/topics_pinned.xlsx 4
```

### 9. Настройте админ-панель под задачи сотрудника

**Что реализовано.** Пять рабочих сценариев модератора закрыты пятью разными настройками `TopicAdmin`: число сообщений в колонке, поиск по заголовку и категории, фильтры, группировка формы с полем только для чтения и inline-редактирование сообщений. Решение: счётчик сообщений считается агрегатом `annotate(posts_total=Count("posts"))`, а не вызовом `posts.count()` на каждую строку, — это убирает N+1 и позволяет сортировать колонку через `ordering="posts_total"`.

**Где смотреть в коде.** `forum/admin.py` — `TopicAdmin` (`list_display`, `posts_count` с `@admin.display`, `get_queryset`, `search_fields`, `list_filter`, `fieldsets`, `readonly_fields`, `inlines`), `PostInline` (`extra = 0`, `fields = ("owner", "body")`), `CategoryAdmin`, `PostAdmin`; `forum/models.py` — `__str__` всех трёх моделей (понятные подписи объектов); `forum/tests/test_admin_scenarios.py` — `TopicAdminConfigTests` и `AdminPageTests`; `forum/tests/test_admin_registration.py` (2 теста).

**Как повторить.** Исходные данные: seed-база. Роль: `admin / admin12345` (anna и boris не персонал). Открыть `/admin/forum/topic/` и проверить:

| Сценарий | Настройка в `TopicAdmin` | Ожидаемый результат |
|----------|--------------------------|---------------------|
| 1. «Сколько сообщений в теме» | `posts_count` + `@admin.display(description="Сообщений", ordering="posts_total")`, `get_queryset()` с `annotate` | колонка **«Сообщений»**: у темы 1 — `2`, у темы 7 — `1`, остальные `0`; клик сортирует |
| 2. «Найти тему по слову» | `search_fields = ("title", "category__name")` | поиск `Python` → 5 тем; `Практика` → 5 тем категории |
| 3. «Отфильтровать по категории и флагам» | `list_filter = ("category", "is_closed", "pinned", "moderated")` | Категория «Учёба» + Закрыта «Да» → 1 тема (id 4); в URL `?category__id__exact=1&is_closed__exact=1` |
| 4. «Аккуратно редактировать тему» | `fieldsets` (`Основное`, `Состояние`, `Служебное` с `classes=("collapse",)`) + `readonly_fields = ("created_at",)` | три блока, «Служебное» свёрнуто, `created_at` серый и недоступен |
| 5. «Править сообщения на странице темы» | `PostInline(admin.TabularInline)`, `inlines = [PostInline]`, `extra = 0` | внизу формы блока **«Сообщения»**: у темы 1 — 2 строки; правки сохраняются кнопкой **Сохранить** |

Тесты: `.venv/bin/python manage.py test forum.tests.test_admin_scenarios forum.tests.test_admin_registration` → `Ran 13 tests ... OK` и `Ran 2 tests ... OK`.

### 10. Подготовиться к ответам на вопросы по своему проекту

**Что реализовано.** Подготовлены ответы на три вопроса преподавателя: контрольный вариант 18 (перенос темы из «Учёбы» в «Практику»), отличие MTV от MVC и выбор `on_delete`; дополнительно — про `Q`-операторы, `403` против `404` и CSRF. Решение: каждый ответ даёт определение, пример из этого кода и указание, где его показать на защите — это позволяет продемонстрировать механизм, а не только пересказать теорию.

**Где смотреть в коде.** `docs/14-defense-qa.md` — 30 вопросов (Django 1–20, DRF 1–10) и контрольный вопрос варианта 18; `docs/13-acceptance-checklist.md`, раздел 10 — краткие ответы со ссылками; подтверждение в коде: `forum/models.py` (`Topic.category`, `Post.topic`, `Post.owner`), `forum/views.py` (`get_permissions`, `PostViewSet.get_queryset`), `forum/queries.py`, `forum_project/urls.py`, `forum/urls.py`.

**Как повторить.** Исходные данные: seed-база. Роль: `admin` для админки, `anna` для API. Контрольный вопрос — выполнить в shell и сравнить `curl`-ответы:

```bash
.venv/bin/python manage.py shell
>>> from forum.models import Topic
>>> t = Topic.objects.get(pk=1)
>>> Topic.objects.filter(pk=t.pk).update(category_id=2)
1
>>> t.refresh_from_db(); print(t.category_id, Post.objects.filter(topic_id=t.pk).count())
2 2
curl "http://127.0.0.1:8000/api/topics/?category=1"   # было 4, стало 3 темы
curl "http://127.0.0.1:8000/api/topics/?category=2"   # было 5, стало 6 тем
curl http://127.0.0.1:8000/api/topics/1/              # category: 2, category_name: "Практика"
curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/  # её сообщения в теме 1 остались
```

Ожидаемо: меняется только `topic.category_id`; `Post.topic_id` не меняется (никакого каскада нет), старые сообщения anna и boris остаются видимыми своим авторам; у темы одна категория, потому что это `ForeignKey`, а не `ManyToManyField`; `Topic.history` добавит версию с новым значением. Полные формулировки — в [14-defense-qa.md](14-defense-qa.md).

### 11. Написать два сложных запроса с помощью Q-объектов

**Что реализовано.** Два ORM-запроса в `forum/queries.py` используют все три оператора: `|` (ИЛИ) внутри скобок расширяет выборку, `&` (И) сужает её до нужной категории, `~` (НЕ) исключает закрытые/немодерируемые темы. Решение: скобки задают приоритет `|` над `&`, а `created_at__date__gte` сравнивает дату, а не момент времени.

**Где смотреть в коде.** `forum/queries.py` — `pinned_or_recent_open_topics(category_id, since_date)` и `pinned_or_open_moderated_topics(category_id)`; `forum/tests/test_q_queries.py` — `QueryOneTests`, `QueryTwoTests` (`test_returns_exact_id_set`, `test_sql_contains_or_and_not`, пустая категория, стабильность); `forum/models.py` — `Meta.ordering`; [04-filtering-and-q.md, §5](04-filtering-and-q.md#5-два-q-запроса-forumqueriespy).

Код запросов (дословно):

```python
def pinned_or_recent_open_topics(category_id, since_date):
    return Topic.objects.filter(
        (Q(pinned=True) | Q(created_at__date__gte=since_date))
        & Q(category_id=category_id)
        & ~Q(is_closed=True)
    )


def pinned_or_open_moderated_topics(category_id):
    return Topic.objects.filter(
        (Q(pinned=True) | Q(is_closed=False))
        & Q(category_id=category_id)
        & ~Q(moderated=False)
    )
```

| Запрос | Включены | Исключены | Почему |
|--------|----------|-----------|--------|
| `pinned_or_recent_open_topics(2, date(2030, 5, 1))` → `{3, 7, 8}` | 3 «Django REST framework» (`Q(pinned=True)`, хотя дата 2030-03-05 раньше); 7 «Тестирование API» (закреплена и дата ровно 2030-05-01 — граница включительна); 8 «Docker с нуля» (дата 2030-05-10 ≥ `since`) | 2 «Python advanced» (не закреплена, дата 2030-02-01 < `since`); 5 «FastAPI или Django» (2030-04-01 < `since`); тема 4 (другая категория и закрыта — отсекается `& Q(category_id=2)` и `~Q(is_closed=True)`); все темы других категорий | `|` — «закреплена ИЛИ свежая», `&` — «и в категории 2», `~` — «и не закрытая» |
| `pinned_or_open_moderated_topics(2)` → `{2, 5, 7}` | 2 «Python advanced» (открыта и `moderated=True`); 5 «FastAPI или Django» (открыта и модерирована); 7 «Тестирование API» (закреплена и модерирована) | 3 «Django REST framework» и 8 «Docker с нуля» — у обеих `moderated=False`, их убирает `~Q(moderated=False)`; закрытые темы (4, 10, 12) не проходят `Q(is_closed=False)` (и находятся в других категориях); темы категорий 1 и 3 — через `& Q(category_id=2)` | `|` — «закреплена ИЛИ открыта», `&` — «и категория 2», `~` — «и исключает темы без модерации» |

**Как повторить.** Исходные данные: seed-база. Роль: любая, запросы в `manage.py shell`.

```bash
.venv/bin/python manage.py shell
>>> from datetime import date
>>> from forum.queries import pinned_or_recent_open_topics, pinned_or_open_moderated_topics
>>> set(pinned_or_recent_open_topics(2, date(2030, 5, 1)).values_list("id", flat=True))
{3, 7, 8}
>>> set(pinned_or_open_moderated_topics(2).values_list("id", flat=True))
{2, 5, 7}
>>> str(pinned_or_open_moderated_topics(2).query)  # содержит OR и NOT
```

Ожидаемо: набора `{3, 7, 8}` и `{2, 5, 7}` (проверено выполнением). Списки идут в порядке `Meta.ordering` — `3, 8, 7` и `5, 2, 7`, поэтому для проверки набора используется `set(...)`. Тесты: `Ran 12 tests ... OK`.

### 12. Реализовать три бизнес-правила

**Что реализовано.** Три правила варианта 18: только открытая тема; непустой текст после `strip()`; длина после `strip()` не более 2000. Решение: поле объявлено как `CharField(trim_whitespace=False, allow_blank=True)`, чтобы `validate_body` сам вернул доменное сообщение и сохранил обрезанный текст, а `CheckConstraint post_body_not_blank` страхует от пустой строки даже в обход API.

**Где смотреть в коде.** `forum/serializers.py` — `PostSerializer.validate_topic`, `PostSerializer.validate_body`; `forum/models.py` — `Post.Meta.constraints` (`CheckConstraint`); `forum/tests/test_business_rules.py` — `RuleOneOpenTopicTests`, `RuleTwoNonBlankBodyTests`, `RuleThreeLengthTests`, `SharedRulesTests` (18 тестов); `forum/tests/test_models.py::test_check_constraint_rejects_empty_body`; `forum/tests/test_topic_actions.py::SharedValidationTests`.

**Как повторить.** Исходные данные: 4 сообщения в чистой базе; роль `anna`. Перед проверкой и после неё: `.venv/bin/python manage.py shell -c "from forum.models import Post; print(Post.objects.count())"` → `4`.

| Правило | Валидный запрос → успех | Невалидный запрос → `400`, БД не меняется |
|---------|-------------------------|-------------------------------------------|
| 1. Открытая тема | `-d '{"topic": 1, "body": "В открытую тему"}'` → `201` | `-d '{"topic": 4, "body": "В закрытую тему"}'` → `{"topic": ["Тема закрыта: новые сообщения запрещены."]}` |
| 2. Непустой текст | `-d '{"topic": 1, "body": "  Текст  "}'` → `201`, в БД `"Текст"` | `-d '{"topic": 1, "body": "   "}'` → `{"body": ["Текст сообщения не может быть пустым."]}`; без поля `body` → `{"body": ["Обязательное поле."]}` |
| 3. Не более 2000 | `BODY=$(.venv/bin/python -c "print('x'*2000, end='')")` → `201`, `len(body) == 2000` | `BODY=$(.venv/bin/python -c "print('x'*2001, end='')")` → `{"body": ["Текст сообщения не должен превышать 2000 символов."]}` |

Все запросы — `curl -u anna:anna12345 -H "Content-Type: application/json" -d '<тело>' http://127.0.0.1:8000/api/posts/`. То же невалидное тело через второй маршрут:

```bash
curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "   "}' http://127.0.0.1:8000/api/topics/1/create-posts/
# ➜ 400, ключ body; тема берётся из URL
```

Ожидаемо: после каждого `400` счётчик `Post` прежний (4), старые записи не изменены. Частая ошибка — мерить длину до обрезки: `"  " + 2000 x + "  "` проходит успешно, потому что после `strip()` ровно 2000 символов.

### 13. Сделать два дополнительных действия во ViewSet через @action

**Что реализовано.** Оба действия варианта 18: `GET /api/topics/pinned/` (`detail=False`, публичное) и `POST /api/topics/{id}/create-posts/` (`detail=True`, только для вошедших). Тема во втором случае жёстко берётся из URL (`self.get_object()`), поле `topic` из тела игнорируется, автор — `request.user`. Решение: оба маршрута создания используют один и тот же `PostSerializer` с `context=self.get_serializer_context()`, поэтому валидация и ответы `400` идентичны, а `get_permissions()` меняет политику только для `create_posts`.

**Где смотреть в коде.** `forum/views.py` — `TopicViewSet.pinned`, `TopicViewSet.create_posts`, `TopicViewSet.get_permissions`, `_paginated_topics`; `forum/serializers.py` — `PostSerializer` (`validate_topic`, `validate_body`); `forum/models.py` — `Topic.is_closed`; `forum/tests/test_topic_actions.py` — `PinnedActionTests`, `CreatePostsActionTests` (`test_client_sent_topic_is_ignored`, `test_anonymous_create_returns_403_without_row`, `test_unknown_topic_returns_404_without_row`, `test_closed_topic_returns_400_without_extra_row`), `SharedValidationTests` (15 тестов); `forum/tests/test_business_rules.py::SharedRulesTests`.

**Как повторить.** Исходные данные: seed-база; роли: гость и `anna`.

```bash
curl http://127.0.0.1:8000/api/topics/pinned/
curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "Через действие", "topic": 999}' http://127.0.0.1:8000/api/topics/1/create-posts/
curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "x"}' http://127.0.0.1:8000/api/topics/4/create-posts/
curl -i -H "Content-Type: application/json" -d '{"body": "anon"}' http://127.0.0.1:8000/api/topics/1/create-posts/
curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "y"*2001}' http://127.0.0.1:8000/api/posts/
```

Ожидаемо: `200` и 4 закреплённые темы; `201` с `"topic": 1` (присланный `999` проигнорирован), `"owner": 2`, `"owner_username": "anna"`; `400` с ключом `topic` для закрытой темы 4; `403` без входа; одинаковые `400` с ключом `body` на обоих маршрутах при длинном/пустом тексте; тесты `Ran 15 tests ... OK`.

### 14. Настройте выгрузку в Excel под реальные задачи пользователей

**Что реализовано.** Два сценария выгрузки описаны и реализованы action-ами админки: полный отчёт по форуму (12 строк) и отдельный файл закреплённых обсуждений (4 строки). Решение: отбор строк задаёт параметр `scope` (`pinned` или пусто/`all`) в двух одноимённых методах — `TopicAdmin.get_export_queryset()` для встроенной страницы экспорта и `TopicExportResource.get_export_queryset()` для собственных действий. В обоих сначала берётся `request.export_scope`, затем `request.GET.get("scope")`; при `scope="pinned"` добавляется `filter(pinned=True)`. У встроенной страницы `TopicAdmin.get_export_queryset` дополнительно временно убирает `scope` из `request.GET` до вызова `ExportMixin`, иначе `ChangeList` принял бы его за фильтр по несуществующему полю `Topic.scope` и вернул ошибку 500. Поэтому `?scope=pinned` работает только на адресе `/admin/forum/topic/export/`, а на обычном списке `/admin/forum/topic/?scope=pinned` Django отклонит незнакомый параметр редиректом `?e=1` — это другой адрес, не страница экспорта.

| | Сценарий A — «Отчёт по всему форуму» | Сценарий B — «Только важные темы» |
|---|---|---|
| **Зачем** | Модератору нужен полный список тем для отчёта | Модератору нужен отдельный файл с закреплёнными обсуждениями |
| **Строки** | все 12 тем | только `pinned=True`: id 1, 3, 7, 11 (4 строки) |
| **Поля** | `ID, Категория, Заголовок темы, Дата создания, Статус, Закреплена, Модерация` | те же 7 колонок |
| **Кастомизация** | `scope` не задан → `select_related("category").order_by("id")`; `dehydrate_*` превращают id в название, дату в `ДД.ММ.ГГГГ ЧЧ:ММ`, флаги в русские подписи | действие выставляет `request.export_scope = "pinned"`, `get_export_queryset` добавляет `filter(pinned=True)`; форматирование то же |

Три метода на конкретных строках эталонного `docs/examples/topics_all.xlsx`:

| Метод ресурса | Пример из файла | Что видно |
|---------------|-----------------|-----------|
| `get_export_queryset(request)` | без `scope` → 12 строк; `scope="pinned"` → 4 строки (1, 3, 7, 11) | отбор строк управляется действием админки / параметром `scope` |
| `dehydrate_category_name(topic)` | строка `1 | Учёба | Python для начинающих | …`; у темы 3 — «Практика» | вместо `category_id=1` написано название «Учёба» |
| `dehydrate_created_at_human(topic)` | `09.01.2030 21:00` (тема 1), `30.04.2030 21:00` (тема 7) | формат `ДД.ММ.ГГГГ ЧЧ:ММ`, значение хранится в UTC |

Остальные подписи: `dehydrate_status` → «Открыта»/«Закрыта», `dehydrate_pinned_label` → «Да»/«Нет», `dehydrate_moderated_label` → «Прошла»/«Ожидает»; например тема 4 — `Закрыта / Нет / Прошла`, тема 3 — `Открыта / Да / Ожидает`.

**Где смотреть в коде.** `forum/resources.py` — `TopicExportResource` (`get_export_queryset`, `dehydrate_category_name`, `dehydrate_created_at_human`, `dehydrate_status`, `dehydrate_pinned_label`, `dehydrate_moderated_label`, `Meta.export_order`); `forum/admin.py` — `TopicAdmin.get_export_queryset` (встроенная страница: снимает `scope` из `GET` перед `ChangeList` и фильтрует закреплённые), `export_all_topics_xlsx`, `export_pinned_topics_xlsx`, `formats`, `resource_class`; `docs/examples/topics_all.xlsx` (12 строк), `docs/examples/topics_pinned.xlsx` (4 строки), `docs/examples/README.md`; `forum/tests/test_export.py` (16 тестов).

**Как повторить.** Исходные данные: seed-база. Роль: `admin`. В `/admin/forum/topic/` поставить галочку, выбрать «Скачать XLSX: все темы» → **Выполнить** → файл `forum_topics_all.xlsx`; повторить с «Скачать XLSX: закреплённые темы» → `forum_topics_pinned.xlsx`. Сравнить с эталонами (проверено: 12 и 4 строки данных, 7 колонок, заголовки совпадают). Пересборка эталонов: `.venv/bin/python docs/generate_assets.py`. Тот же сценарий B через встроенную форму: открыть `/admin/forum/topic/export/?scope=pinned` (200, форма экспорта), отправить форму — скачается XLSX с 4 закреплёнными темами; порядок строк здесь по заголовку (`id 3, 11, 1, 7`, как в списке админки), а через действие выше — по `id` (`1, 3, 7, 11`), набор тем один и тот же. Без `scope` встроенная форма выгружает все 12 тем. Частая ошибка — ждать `True/False` вместо «Да/Нет» и «Прошла/Ожидает» или сравнивать дату XLSX с московской напрямую (сдвиг −3 ч), а также добавлять `?scope=pinned` к списку `/admin/forum/topic/` вместо адреса `/export/` (список ответит редиректом `?e=1`).

### 15. Подключить проверку кода линтером

**Что реализовано.** `pylint` с плагином `pylint-django` проверяет реальный код `forum/` (включая тесты) и `forum_project/` и выдаёт **9.95/10** при пороге `--fail-under=9`. Решение: конфигурация лежит в `pyproject.toml`, а подавления — только точечные и с объяснением рядом с кодом; массовых `disable=R/C/W` нет, сообщения `R0801 (duplicate-code)` оставлены в выводе и учитываются в оценке.

**Где смотреть в коде.** `pyproject.toml` — `[tool.pylint.main]`: `load-plugins = ["pylint_django"]`, `django-settings-module`, `ignore = ["migrations", ".venv", "docs", "staticfiles"]`, `ignore-paths = ["manage.py"]`, `max-line-length = 100`, `max-attributes = 10`, `max-args = 7`; `forum/views.py:26` (`TopicViewSet`, `too-many-ancestors`) и `:175` (`PostViewSet`, то же — число предков диктуется DRF), `forum/views.py:149` (`create_posts`, `unused-argument` для `pk` — аргумент обязателен для detail-маршрута, тема берётся через `self.get_object()`); `forum/resources.py:25` (`Meta`, `too-few-public-methods` — декларативный контейнер `django-import-export`); `forum/tests/test_history.py:18` (`protected-access` — обращение к документированному хуку `_history_user`); `docs/generate_assets.py:64` (`_FakeRequest`, в игнорируемом каталоге, на оценку не влияет). Обоснования — [12-lint.md, §3](12-lint.md#3-обоснование-каждого-точечного-отключения).

**Как повторить.** Исходные данные: не нужны. Роль: любая.

```bash
# Linux/macOS, из корня репозитория
source .venv/bin/activate
pylint forum forum_project --fail-under=9
echo $?   # ➜ 0
```

```powershell
# Windows (PowerShell), из корня репозитория
.venv\Scripts\Activate.ps1
pylint forum forum_project --fail-under=9
$LASTEXITCODE   # ➜ 0
```

Эквивалент без активации: `.venv/bin/pylint forum forum_project --fail-under=9` (Linux/macOS) или `.venv\Scripts\pylint.exe forum forum_project --fail-under=9` (Windows). Ожидаемо: последняя строка `Your code has been rated at 9.95/10`, код возврата `0`, в выводе есть `R0801`, но нет сообщений уровня `E`. Проверено запуском.

### 16. Запустить проект локально и в Docker

**Что реализовано.** Проект поднимается двумя способами: локально через `runserver` и в контейнере через `gunicorn` (2 worker-а) с SQLite в volume `forum_data`. Решение: настройки читаются из окружения с префиксом `DJANGO_` (`_env_bool`, `_env_list`), поэтому один и тот же код работает в обоих окружениях без правки `settings.py`.

**Где смотреть в коде.** `requirements.txt` (Django 5.2, DRF, django-filter, django-simple-history, django-import-export, openpyxl, whitenoise, gunicorn, pylint); `Dockerfile` (`FROM python:3.12-slim`, `collectstatic` на этапе сборки, `CMD`: `migrate --noinput && seed_demo && gunicorn forum_project.wsgi:application --bind 0.0.0.0:8000 --workers 2`); `docker-compose.yml` (порт `8000:8000`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=*`, `DJANGO_DB_PATH=/app/data/db.sqlite3`, volume `forum_data`); `forum_project/settings.py` (переменные окружения, `STATIC_ROOT`, `WhiteNoiseMiddleware`); [11-local-and-docker.md](11-local-and-docker.md).

**Как повторить.** Локально:

```bash
# Linux/macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
rm -f db.sqlite3 && python manage.py migrate && python manage.py seed_demo
python manage.py runserver        # http://127.0.0.1:8000/
python manage.py test            # 191 тест, OK
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python manage.py migrate; python manage.py seed_demo
python manage.py runserver        # http://127.0.0.1:8000/
python manage.py test            # 191 тест, OK
```

В Docker:

```bash
docker compose up --build                   # или -d для фонового режима
docker compose logs -f web
docker compose exec web python manage.py test
docker compose down                         # volume forum_data остаётся
docker compose down -v                      # остановить и удалить базу в volume
docker compose up --build                   # migrate + seed_demo заново
```

Проверено после `docker compose up --build -d` (статусы `curl`):

| URL | Статус |
|-----|--------|
| `/api/topics/`, `/api/topics/1/`, `/api/topics/pinned/`, `/api/topics/category/2/`, `/api/topics/by-query/?category=2` | `200` |
| `/admin/login/` | `200` |
| `/admin/forum/topic/export/` без входа | `302` (ожидаемый редирект на логин) |
| `/admin/`, `/admin/forum/topic/`, `/admin/forum/topic/1/history/`, `/admin/forum/topic/export/` после входа `admin/admin12345` | `200` |

### 17. Сделать четыре способа фильтрации записей

**Что реализовано.** Показаны четыре независимых механизма: именованный аргумент пути, `DjangoFilterBackend` с `FilterSet`, ручной разбор `request.query_params` и отбор по `request.user`. Решение: адреса трёх действий построены `DefaultRouter`-ом, а для личного списка фильтр встроен в `get_queryset()`, поэтому «четвёртый способ» не требует отдельного параметра URL.

**Где смотреть в коде.** `forum/views.py` — `TopicViewSet.by_category` (`url_path=r"category/(?P<category_id>\d+)"`), `TopicViewSet.by_query` (`url_path="by-query"`, разбор `open`/`moderated`/`category` вручную), `PostViewSet.get_queryset()` (`owner=self.request.user`), вспомогательный метод `_paginated_topics`; `forum/filters.py` — `TopicFilter` (второй способ); `forum/urls.py` — `DefaultRouter`; `forum/tests/test_filter_ways.py` — `NamedPathFilterTests` (6), `FilterSetFilterTests` (5), `QueryParamsActionTests` (9), `RequestUserFilterTests` (5), всего 26 тестов.

**Как повторить.** Исходные данные: seed-база; роли: гость и `anna`.

| № | Способ | Команда | Ожидаемый результат |
|---|--------|---------|---------------------|
| 1 | Именованный аргумент пути | `curl http://127.0.0.1:8000/api/topics/category/2/` | `200`, `count: 5`, id `3, 8, 5, 2, 7` (включая закрытые); `category/abc/` → `404` |
| 2 | `DjangoFilterBackend` + `FilterSet` | `curl "http://127.0.0.1:8000/api/topics/?category=2&pinned=true"` | `200`, `count: 2`, id `3, 7` |
| 3 | Ручной разбор `request.query_params` | `curl "http://127.0.0.1:8000/api/topics/by-query/?category=2&open=true"`; `curl "http://127.0.0.1:8000/api/topics/by-query/?category=1&open=true"` | `200`, `count: 5`, id `3, 8, 5, 2, 7`; для категории 1 — `count: 3`, id `6, 1, 9` (закрытая тема 4 исключена); `category=abc` → `400` |
| 4 | Отбор по `request.user` | `curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/` | `200`, `count: 2`, id `1, 2` (только anna; чужие id 3, 4 не видны) |

Тесты: `.venv/bin/python manage.py test forum.tests.test_filter_ways` → `Ran 26 tests ... OK`. Параметра `open` нет среди пяти фильтров `TopicFilter` — он разбирается только в `by_query`.

---

## 3. Результаты проверки

| Проверка | Команда | Фактический результат (проверено) |
|----------|---------|-----------------------------------|
| Все автоматические тесты | `.venv/bin/python manage.py test` | `Ran 191 tests in 151.484s` / `OK` |
| Статический анализ | `.venv/bin/pylint forum forum_project --fail-under=9` | `Your code has been rated at 9.95/10`, код возврата `0`, есть `R0801`, нет `E` |
| Демо-данные | `.venv/bin/python manage.py seed_demo` | пользователей `3`, категорий `3`, тем `12`, сообщений `4` (`admin/admin12345`, `anna/anna12345`, `boris/boris12345`) |
| Локальный API | `curl http://127.0.0.1:8000/api/topics/` | `200`, `count: 12`, 10 записей на странице, `next != null` |
| Docker API | `docker compose up --build` + `curl` | `200` для `/api/topics/`, `/api/topics/1/`, `/api/topics/pinned/`, `/api/topics/category/2/`, `/api/topics/by-query/?category=2`, `/admin/login/`; `200` для страниц админки после входа; `302` для `/admin/forum/topic/export/` без входа |
| Два `Q`-запроса | shell: `set(pinned_or_recent_open_topics(2, date(2030,5,1))...)` / `set(pinned_or_open_moderated_topics(2)...)` | `{3, 7, 8}` и `{2, 5, 7}` |
| История темы | `/admin/forum/topic/1/history/` | `200`, «Создано» + «Изменено», `Заголовок: Python для начинающих → Python для новичков`, `admin` |
| XLSX-выгрузки | открыть `docs/examples/topics_all.xlsx` / `topics_pinned.xlsx` | 12 и 4 строки данных, 7 колонок, заголовки `ID | Категория | Заголовок темы | Дата создания | Статус | Закреплена | Модерация` |

Карта тестов по файлам (итого 191):

| Файл | Тестов | Файл | Тестов |
|------|:------:|------|:------:|
| `forum/tests/test_models.py` | 18 | `forum/tests/test_topic_actions.py` | 15 |
| `forum/tests/test_seed_command.py` | 5 | `forum/tests/test_business_rules.py` | 18 |
| `forum/tests/test_catalog_api.py` | 15 | `forum/tests/test_history.py` | 13 |
| `forum/tests/test_personal_posts_api.py` | 15 | `forum/tests/test_export.py` | 16 |
| `forum/tests/test_pagination.py` | 10 | `forum/tests/test_admin_registration.py` | 2 |
| `forum/tests/test_topic_filters.py` | 7 | `forum/tests/test_admin_scenarios.py` | 13 |
| `forum/tests/test_search.py` | 6 | `forum/tests/test_filter_ways.py` | 26 |
| `forum/tests/test_q_queries.py` | 12 | | |

**Как самостоятельно проверить:** выполнить Шаг 0 из [13-чек-листа](13-acceptance-checklist.md#шаг-0-чистая-база-и-запуск-делается-один-раз-перед-всеми-проверками) (удалить `db.sqlite3`, `migrate`, `seed_demo`), затем прогонять проверки по порядку разделов 1–17 того же чек-листа. Тесты используют отдельную тестовую БД и не портят рабочую; `runserver` для них не нужен. Если числа не совпали — база не «чистая» (см. раздел «Устранение неполадок» чек-листа).

---

## 4. Ссылки на материалы

- [docs/README.md](README.md) — оглавление документации, карта проекта и быстрый старт.
- [docs/13-acceptance-checklist.md](13-acceptance-checklist.md) — чек-лист приёмки пунктов 1.1–17 с точными командами и ожидаемыми результатами.
- [docs/14-defense-qa.md](14-defense-qa.md) — ответы на вопросы защиты и контрольный вопрос варианта 18.
- [docs/pydoc/index.html](pydoc/index.html) — сгенерированная HTML-документация по модулям (`forum.models`, `forum.views`, `forum.serializers`, `forum.queries`, `forum.resources`, `forum.admin` и др.).
- [docs/examples/topics_all.xlsx](examples/topics_all.xlsx) — образец выгрузки всех 12 тем.
- [docs/examples/topics_pinned.xlsx](examples/topics_pinned.xlsx) — образец выгрузки 4 закреплённых тем.
- [docs/examples/README.md](examples/README.md) — описание колонок и содержимого XLSX, в том числе пояснение сдвига даты на −3 ч.
- Дополнительно: [01-архитектура](01-architecture.md), [02-модель данных](02-data-model.md), [03-API](03-api.md), [04-фильтрация и Q](04-filtering-and-q.md), [05-действия](05-actions.md), [06-история](06-history.md), [07-экспорт](07-export.md), [08-админка](08-admin.md), [09-бизнес-правила](09-business-rules.md), [10-тестирование](10-testing.md), [11-локальный запуск и Docker](11-local-and-docker.md), [12-линтер](12-lint.md).
