# Вопросы к индивидуальной защите: Django и Django REST Framework

Шпаргалка по 30 вопросам (Django — 1–20, DRF — 1–10) + контрольный вопрос
18-го варианта. Все примеры взяты из этого проекта: онлайн-форум на Django
5.2 + DRF. Ответ на каждый вопрос построен по одной схеме: **краткий заголовок
→ определение → 1–2 примера из проекта → где показать на защите**.

Как пользоваться: открыть указанный файл, показать код, затем подкрепить
примерами из `manage.py shell`, `curl` или тестов. Сокращения: `qs` — QuerySet,
`API` — REST API форума.

---

## Часть 1. Django

### 1. Архитектура MTV (Model–Template–View) и её отличие от MVC

**Определение.** В классическом MVC: `Model` — данные и бизнес-логика,
`View` — отображение (UI), `Controller` — обработка входящих запросов и выбор
ответа. В Django та же идея называется MTV: `Model` — классы `models.Model` и
ORM, `Template` — шаблоны отображения (в нашем API их роль выполняет
сериализатор, отдающий JSON), `View` — функция или класс, который получает
`request` и возвращает `response`. Роль контроллера в Django берёт на себя сам
фреймворк: `ROOT_URLCONF` по URL находит view и передаёт ему запрос. Ключевое
отличие — терминология и то, что «View» в Django это не вёрстка, а код-обработчик,
а «Template» — отдельный слой шаблонизации.

**Примеры в проекте.**

- Слой `Model`: `forum/models.py` — классы `Category`, `Topic`, `Post`.
- Слой `View`: `forum/views.py` — `TopicViewSet` (методы `pinned`,
  `by_category`, `by_query`, `create_posts`) и `PostViewSet`.
- «Контроллер»: `forum_project/urls.py` (`path("api/", include("forum.urls"))`)
  и `forum/urls.py` (`router.register("topics", TopicViewSet, basename="topic")`).
- Вместо HTML-шаблона: `forum/serializers.py` — `TopicSerializer` превращает
  модель в JSON (`category_name = serializers.CharField(source="category.name", read_only=True)`).

```python
# forum/views.py, строка 26 и 39-40
class TopicViewSet(ReadOnlyModelViewSet):
    queryset = Topic.objects.select_related("category")
    serializer_class = TopicSerializer
```

**Где показать на защите.** Нарисовать цепочку
`GET /api/topics/ → forum_project/urls.py → forum/urls.py → TopicViewSet.list()
→ TopicSerializer → Response(JSON)`, открыв эти четыре файла. Отдельно
сказать: шаблонов в проекте нет, потому что API отдаёт JSON.

### 2. Структура Django-проекта и система приложений (apps)

**Определение.** Проект — конфигурация и точки входа (`settings.py`,
`urls.py`, `wsgi.py`/`asgi.py`, `manage.py`). Приложение — переиспользуемый
модуль с моделями, представлениями и миграциями. Приложения перечисляются в
`INSTALLED_APPS`; каждое может иметь `apps.py` с `AppConfig`. Так Django знает,
где искать модели, шаблоны, статику и команды управления.

**Примеры в проекте.**

- Проект `forum_project/`: `forum_project/settings.py` (все настройки, в том
  числе `ROOT_URLCONF = "forum_project.urls"`), `forum_project/urls.py`
  (`admin/`, `api/`, `api-auth/`).
- Приложение `forum/`: `models.py`, `views.py`, `serializers.py`, `admin.py`,
  `filters.py`, `pagination.py`, `queries.py`, `resources.py`, `urls.py`,
  `migrations/`, `tests/`, `management/commands/seed_demo.py`.
- Регистрация: `"forum.apps.ForumConfig"` в `INSTALLED_APPS`
  (`forum_project/settings.py`, строка 68), при этом `forum/apps.py` задаёт
  `name = "forum"`, `verbose_name = "Онлайн-форум"`.

**Где показать на защите.** Показать дерево каталогов и `INSTALLED_APPS`,
затем `ForumConfig`; упомянуть, что `manage.py seed_demo` найден именно потому,
что приложение `forum` установлено.

### 3. HTTP-методы: GET / POST / PUT / PATCH / DELETE

**Определение.** `GET` — чтение, данные в строке запроса (`?category=1`),
безопасный и идемпотентный, может кешироваться. `POST` — создание/действие,
данные в теле, не идемпотентный, не кешируется. `PUT` — полная замена ресурса
(идемпотентный), `PATCH` — частичное изменение, `DELETE` — удаление
(идемпотентный). DRF сопоставляет методы с действиями вьюсета: `GET list` /
`GET retrieve` / `POST create` / `PUT update` / `PATCH partial_update` /
`DELETE destroy`.

**Примеры в проекте.**

- `GET /api/topics/?category=1` — чтение списка с фильтром `TopicFilter.category`
  (`forum/filters.py`, строка 32).
- `POST /api/posts/` с телом `{"topic": 1, "body": "Сообщение"}` — создание
  (`PostViewSet` → `CreateModelMixin` → `perform_create`).
- `DELETE /api/posts/{id}/` — удаление (`DestroyModelMixin`), `204`.
- `PUT`, `PATCH`, `DELETE` на `/api/topics/{id}/` дают `405`, потому что
  `TopicViewSet` наследует `ReadOnlyModelViewSet` — см. тесты
  `forum/tests/test_catalog_api.py` (`TopicDetailReadOnlyTests`).

**Где показать на защите.** Показать `curl -X GET/POST/DELETE ...` и методы
`test_put_is_not_allowed`, `test_patch_is_not_allowed`,
`test_delete_is_not_allowed` в `forum/tests/test_catalog_api.py`.

### 4. Ответы сервера и HTTP-статусы (200, 201, 204, 400, 401, 403, 404, 405, 500)

**Определение.** `HttpResponse` — базовый ответ Django (по умолчанию `text/html`,
тело — строка); `JsonResponse` — ответ Django с JSON и типом
`application/json`; `Response` — ответ DRF, который рендерится в формат по
переговорам клиента (JSON/Browsable API), данные доступны как `response.data`
до рендеринга. Группы статусов: `2xx` — успех (200 OK, 201 Created, 204 No
Content), `3xx` — перенаправление (301, 302, 304), `4xx` — ошибка клиента
(400, 401, 403, 404, 405), `5xx` — ошибка сервера (500, 502, 503).

**Примеры в проекте.**

| Код | Где возвращается в этом проекте |
|-----|---------------------------------|
| `200` | `GET /api/topics/`, `GET /api/topics/{id}/`, `GET /api/topics/pinned/`, `GET /api/topics/by-query/`, `GET /api/posts/` — см. `forum/tests/test_catalog_api.py`, `TopicListReadTests.test_guest_can_list_topics` |
| `201` | `POST /api/posts/` и `POST /api/topics/{id}/create-posts/`; в `forum/views.py` строка 171 явно `Response(serializer.data, status=201)` |
| `204` | `DELETE /api/posts/{id}/` своего сообщения — `forum/tests/test_personal_posts_api.py`, `PostDeleteTests.test_delete_own_post_returns_204_and_removes_row` |
| `400` | невалидный `body`, закрытая тема (`validate_topic`), нечисловой `category` в `/api/topics/by-query/` (`ValidationError` в `by_query`, строка 121) |
| `401` | в текущей конфигурации не выдаётся: первым стоит `SessionAuthentication`, который не выставляет `WWW-Authenticate`, поэтому аноним получает `403`. Если бы первым был `BasicAuthentication`, DRF вернул бы `401` с заголовком `WWW-Authenticate: Basic` |
| `403` | анонимные `POST`/`GET`/`DELETE` на `/api/posts/` (`permission_classes = [IsAuthenticated]`), анонимный `POST /api/topics/{id}/create-posts/` (`get_permissions`) |
| `404` | `GET /api/topics/999999/`; `DELETE` чужого сообщения или `/api/posts/999999/` (ограничение в `PostViewSet.get_queryset`); нечисловой id в `/api/topics/category/abc/` |
| `405` | `POST /api/topics/`, `PUT`/`PATCH`/`DELETE /api/topics/{id}/` (`ReadOnlyModelViewSet`) |
| `500` | штатно не формируется; возникает только при необработанном исключении (например, недоступна БД). В `HttpResponse` он не конвертируется — показывается как пример группы `5xx` |

```python
# forum/views.py, строка 171
serializer.save(owner=request.user)
return Response(serializer.data, status=201)
```

**Где показать на защите.** Открыть таблицу тестов
`forum/tests/test_catalog_api.py`, `test_personal_posts_api.py`,
`test_topic_actions.py` — там почти все коды из таблицы. Для `401` показать
`curl -i http://127.0.0.1:8000/api/posts/` и объяснить разницу с `403`.

### 5. Middleware в Django

**Определение.** Middleware — класс-«прокладка» между сервером и view. Каждый
слой обрабатывает запрос по порядку super-вниз (`__call__`/`process_view`) и
ответ в обратном порядке. Используется для сессий, аутентификации, CSRF,
сообщений, безопасности, логирования. Свой middleware — класс с
`__init__(get_response)` и `__call__(request)`, который что-то делает до и
после вызова `get_response(request)`; затем добавляется в `MIDDLEWARE`.

**Примеры в проекте.** `forum_project/settings.py`, строки 71–81:

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
]
```

`SessionMiddleware` создаёт `request.session`, `AuthenticationMiddleware` —
`request.user`, `CsrfViewMiddleware` проверяет токен, а
`HistoryRequestMiddleware` (сторонняя библиотека) подставляет пользователя в
`_history_user` для `django-simple-history`.

```python
# как выглядел бы собственный middleware (в проекте нет, демонстрация)
class TimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)
        response["X-Response-Time"] = str(time.monotonic() - start)
        return response
```

**Где показать на защите.** Открыть `MIDDLEWARE` в `settings.py`, объяснить
порядок (`SessionMiddleware` раньше `AuthenticationMiddleware`) и показать, что
`request.user` в `PostViewSet.get_queryset` появляется благодаря middleware.

### 6. CSRF и защита от подделки запросов

**Определение.** CSRF (Cross-Site Request Forgery) — отправка запроса от имени
пользователя без его ведома: браузер сам присылает cookie сессии. Django
защищается `CsrfViewMiddleware`: в IE/POST-форму кладётся скрытое поле
`csrfmiddlewaretoken`, сервер сравнивает его с cookie `csrftoken`; токен
привязан к сессии и меняется при входе. Для сессионной аутентификации защита
нужна именно на `POST/PUT/PATCH/DELETE`, потому что cookie уходит автоматически.
DRF `SessionAuthentication` тоже проверяет CSRF для «небезопасных» методов;
`BasicAuthentication`/токены CSRF не используют — там нет cookie сессии.

**Примеры в проекте.**

- `django.middleware.csrf.CsrfViewMiddleware` в `MIDDLEWARE`
  (`forum_project/settings.py`, строка 76).
- Страница входа `/api-auth/login/` из `rest_framework.urls` (`forum_project/urls.py`,
  строка 15) работает на сессии и содержит `{% csrf_token %}` в шаблоне DRF.
- В тестах `self.client.force_authenticate(user=...)` (`forum/tests/test_personal_posts_api.py`,
  строка 35) подменяет пользователя в обход CSRF: `APIClient` по умолчанию
  создаётся с `enforce_csrf_checks=False`.

**Где показать на защите.** Показать строку с `CsrfViewMiddleware`, зайти
`http://127.0.0.1:8000/api-auth/login/`, найти `csrfmiddlewaretoken` в HTML,
объяснить, почему `curl` с сессионной cookie без токена получит `403 CSRF Failed`.

### 7. Пользователи и аутентификация: `login`, `logout`, `get_user_model()`

**Определение.** `django.contrib.auth` хранит пользователей и сессии.
`login(request, user)` записывает id пользователя и хэш сессии в `request.session`
и кладёт пользователя в `request.user`; `logout(request)` удаляет данные сессии.
`get_user_model()` возвращает активную модель пользователя (указанную в
`AUTH_USER_MODEL`) — так код не привязывается к конкретному классу `User`.
Прямая ссылка на модель — `settings.AUTH_USER_MODEL` в строках и `get_user_model()`
в исполняемом коде.

**Примеры в проекте.**

- `forum/models.py`, строка 93:
  `owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
  related_name="forum_posts", ...)` — связь сообщения с пользователем.
- `forum/tests/test_personal_posts_api.py`, строки 10 и 16:
  `from django.contrib.auth import get_user_model` и `User = get_user_model()`,
  затем `User.objects.create_user(username="anna", password="anna12345")`.
- Вход/выход через `/admin/login/` и `/api-auth/login/`; `request.user` в API
  наполняется `SessionMiddleware` + `AuthenticationMiddleware` и читается в
  `PostViewSet.get_queryset` и `perform_create`.

```python
# демонстрация в shell
>>> from django.contrib.auth import get_user_model
>>> User = get_user_model()
>>> User.objects.get(username="anna").username
'anna'
```

**Где показать на защите.** Показать `settings.AUTH_USER_MODEL` в `models.py`,
`get_user_model()` в тестах и `__str__` сообщения, где используется
`self.owner.username`.

### 8. `reverse` и `reverse_lazy`

**Определение.** `reverse(name, args/kwargs)` получает URL по имени маршрута,
а не по хардкоду — при смене префикса адреса не нужно править код.
`reverse_lazy` откладывает вычисление до первого использования; он нужен там,
где URLConf ещё не загружен (глобальные настройки, аргументы классов,
декораторы). Имена маршрутов в проекте задаёт роутер DRF через `basename`.

**Примеры в проекте.** Проект в коде использует строковые URL (`"/api/posts/"`),
но все имена доступны thanks to `forum/urls.py`:

```python
>>> from django.urls import reverse, reverse_lazy
>>> reverse("topic-list")
'/api/topics/'
>>> reverse("topic-detail", args=[1])
'/api/topics/1/'
>>> reverse("topic-pinned")
'/api/topics/pinned/'
>>> reverse("topic-by-query")
'/api/topics/by-query/'
>>> reverse("topic-by-category", kwargs={"category_id": 2})
'/api/topics/category/2/'
>>> reverse("topic-create-posts", args=[1])
'/api/topics/1/create-posts/'
>>> reverse("post-list")
'/api/posts/'
>>> LOGIN_URL = reverse_lazy("admin:login")   # типичное применение
```

**Где показать на защите.** Открыть `manage.py shell` и выполнить несколько
`reverse(...)` из списка; объяснить, что имя `topic-by-category` образовано от
имени метода `by_category`, а префикс `topic-` — от `basename="topic"`.

### 9. Связи между моделями и `on_delete`

**Определение.** `ForeignKey` — «один ко многим», ключ хранится на стороне
«многих». `ManyToManyField` — «многие ко многим», ключи в отдельной
промежуточной таблице. `OneToOneField` — «один к одному», уникальный внешний
ключ. `on_delete` задаёт поведение при удалении связанной строки:
`CASCADE` — удалить вместе, `PROTECT` — запретить удаление (`ProtectedError`),
`SET_NULL` — обнулить (нужен `null=True`), `SET_DEFAULT`, `SET(value)`,
`DO_NOTHING`, `RESTRICT`. Выбор зависит от бизнес-правила: терять ли историю.

**Примеры в проекте.** `forum/models.py`:

```python
class Topic(models.Model):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="topics", ...)

class Post(models.Model):
    topic = models.ForeignKey(
        Topic, on_delete=models.PROTECT, related_name="posts", ...)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="forum_posts", ...)
```

`PROTECT` для `Topic.category` и `Post.topic`: удалить категорию/тему с
существующими записями нельзя — история форума сохраняется. `CASCADE` для
`owner`: удаление пользователя удаляет его сообщения (вместе с ними не остаётся
« осиротевших» авторов). `ManyToManyField` и `OneToOneField` в проекте не
используются; это другие типы связей; пример M2M: `Topic.tags = ManyToManyField(Tag)`,
O2O: `Profile.user = OneToOneField(User)`.

**Где показать на защите.** Открыть `forum/models.py`, затем в shell сделать
`Category.objects.get(...).delete()` для непустой категории и показать
`ProtectedError`; для `CASCADE` — создать/удалить тестового пользователя в
тестовой БД.

### 10. Класс `Meta` в моделях Django

**Определение.** Вложенный класс `Meta` задаёт метаданные модели, не являющиеся
полями: `ordering` (порядок по умолчанию), `verbose_name`/`verbose_name_plural`
(человекочитаемые имена в админке), `db_table`, `unique_together`,
`constraints`, `indexes`, `get_latest_by`, `permissions`. `Meta.ordering`
важен для стабильной пагинации.

**Примеры в проекте.** `forum/models.py`:

```python
class Category(models.Model):
    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

class Topic(models.Model):
    class Meta:
        ordering = ["title", "id"]      # заголовок, затем id как стабилизатор
        verbose_name = "Тема"
        verbose_name_plural = "Темы"

class Post(models.Model):
    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=~Q(body=""), name="post_body_not_blank"),
        ]
```

**Где показать на защите.** Показать три `class Meta` в `forum/models.py` и
объяснить, что порядок `["title", "id"]` используется в `GET /api/topics/`
(тест `PinnedActionTests.test_pinned_list_ordered_by_title_then_id`).

### 11. Миграции (`makemigrations`, `migrate`)

**Определение.** Миграция — файл с операциями изменения схемы БД, который Django
генерирует по разнице между моделями и состоянием БД. `makemigrations [app]`
создаёт файл, `migrate [app] [number]` применяет его; `sqlmigrate` показывает
SQL, `showmigrations` — статус. Миграции хранят в Git: они являются частью
истории схемы и нужны каждому разработчику и на сервере. Конфликт (две
миграции с одним номером или разные родители) решают `makemigrations --merge`
или перегенерацией одной миграции с правильной зависимостью; нельзя просто
удалить файл, если он уже применён у кого-то ещё.

**Примеры в проекте.** `forum/migrations/0001_initial.py` создаёт `Category`,
`Topic`, `Post`, включает `migrations.swappable_dependency(settings.AUTH_USER_MODEL)`
и `CheckConstraint post_body_not_blank`. `0002_historicaltopic.py` добавляет
таблицу истории от `django-simple-history`. Команды из `docs/README.md`:
`.venv/bin/python manage.py migrate`, затем `manage.py seed_demo`.

```python
# forum/migrations/0001_initial.py, строки 50-58
('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                            related_name='forum_posts',
                            to=settings.AUTH_USER_MODEL, ...)),
('topic', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                            related_name='posts', to='forum.topic', ...)),
...
'constraints': [models.CheckConstraint(
    condition=models.Q(('body', ''), _negated=True),
    name='post_body_not_blank')],
```

**Где показать на защите.** Показать `forum/migrations/`, выполнить
`manage.py showmigrations forum` и `makemigrations --check --dry-run` (должно
быть «No changes detected»).

### 12. Индексы и ограничения на уровне БД

**Определение.** Индекс ускоряет поиск/фильтрацию/сортировку за счёт
дополнительной структуры (цена — место и замедление записи). Добавляется
`db_index=True` на поле или `Meta.indexes = [models.Index(fields=[...])]`.
Ограничение целостности защищает данные: `unique=True`, `UniqueConstraint`,
`CheckConstraint`, `ForeignKey`. Индекс не запрещает дубликаты, `unique` —
запрещает (и одновременно создаёт индекс). `Index` ускоряет, `constraints`
проверяет.

**Примеры в проекте.**

- `unique=True` у `Category.name` (`forum/models.py`, строка 17) — категории не
  дублируются: в БД создаётся UNIQUE-индекс.
- `CheckConstraint(condition=~Q(body=""), name="post_body_not_blank")` в
  `Post.Meta.constraints` — запрещает пустой текст на уровне БД, дублируя
  валидацию сериализатора.
- `db_index=True` в проекте явно не задаётся: индексы внешних ключей
  (`category_id`, `topic_id`, `owner_id`) Django создаёт автоматически.
  Пример добавления: `models.Index(fields=["category", "pinned"],
  name="topic_cat_pin_idx")` в `Topic.Meta.indexes`.

**Где показать на защите.** Открыть `Category.name`, `Post.Meta.constraints`,
миграцию `0001_initial.py`; показать `sqlite3 db.sqlite3 ".indexes forum_category"`,
если нужно доказать UNIQUE-индекс.

### 13. Django ORM и ленивая загрузка QuerySet

**Определение.** QuerySet — объект, представляющий запрос к БД, но не сами
данные. Создание цепочки `filter()`, `exclude()`, `order_by()` не выполняет SQL:
запросrunning occurs при «оценке» (iteration, `list()`, `count()`, `exists()`,
`first()`, срезе с `[:n]`, `str(qs)`, сериализации). QuerySet кеширует результат
после первой оценки; `qs.all()` возвращает копию, `qs.none()` — пустой.

**Примеры в проекте.**

```python
# forum/views.py, строка 39
queryset = Topic.objects.select_related("category")   # SQL ещё не выполнен

# forum/views.py, строка 81 — здесь цепочка всё ещё ленивая
queryset = self.filter_queryset(self.get_queryset()).filter(pinned=True)
return self._paginated_topics(queryset)

# forum/queries.py, строки 16-20 — тоже ленивый QuerySet
def pinned_or_recent_open_topics(category_id, since_date):
    return Topic.objects.filter(
        (Q(pinned=True) | Q(created_at__date__gte=since_date))
        & Q(category_id=category_id)
        & ~Q(is_closed=True)
    )
```

SQL выполнится в `paginate_queryset` / `len(page)` / при обращении к
`serializer.data`.

```python
>>> qs = Topic.objects.filter(pinned=True)
>>> qs.query          # запрос сформирован, но не выполнен
>>> list(qs)          # вот здесь уходит SELECT
```

**Где показать на защите.** В shell: создать qs, напечатать `qs.query`, затем
`list(qs)`; показать `connection.queries` (при `DEBUG=True`) или тест
`test_q_queries.py::test_sql_contains_or_and_not`, где `str(qs.query)` содержит
`OR` и `NOT`.

### 14. Оптимизация: `select_related`, `prefetch_related` и проблема N+1

**Определение.** Проблема N+1: один запрос получает список, затем для каждой
строки отдельным запросом догружается связь. `select_related` делает один
`JOIN` и подходит для `ForeignKey`/`OneToOneField` (один объект на строку).
`prefetch_related` делает два запроса (список + `IN (...)`) и объединяет в Python —
нужен для `ManyToManyField` и обратных связей («многие»).

**Примеры в проекте.**

- `TopicViewSet.queryset = Topic.objects.select_related("category")` —
  `category_name` в `TopicSerializer` берётся из `category.name` без N+1.
- `PostViewSet.get_queryset()` — `Post.objects.select_related("topic", "owner")`
  (строки 200–202): сериализатор читает `topic_title` и `owner_username`, не
  делая запрос на каждый пост.
- `TopicAdmin.get_queryset()` — `select_related("category").annotate(posts_total=Count("posts"))`:
  счётчик сообщений одним запросом с `GROUP BY`, а не `obj.posts.count()` в
  цикле (`forum/admin.py`, строки 62–67).

**Где показать на защите.** Показать три строки кода и в shell сравнить
`len(connection.queries)` для `Topic.objects.all()` и
`Topic.objects.select_related("category")` при обращении к `.category.name`.

### 15. `F()`-выражения и `Q()`-объекты

**Определение.** `F("field")` ссылается на значение поля в БД внутри запроса —
позволяет сравнивать поля друг с другом и делать атомарные обновления
(`F("counter") + 1` без гонки). `Q()` инкапсулирует условие; условия объединяются
`&` (И), `|` (ИЛИ), `~` (НЕ), groupings скобками. Это даёт SQL `AND/OR/NOT` без
сырого SQL.

**Примеры в проекте.** `Q` используется в двух функциях `forum/queries.py`:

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

Ещё `~Q(body="")` внутри `CheckConstraint` в `Post.Meta`. `F()` в проекте не
применяется —8472 demonstration на наших моделях в shell:

```python
>>> from django.db.models import F
>>> Topic.objects.filter(title=F("category__name"))       # сравнение двух полей
>>> Post.objects.filter(body=F("topic__title"))
>>> Topic.objects.update(pinned=F("moderated"))            # atomic UPDATE
```

**Где показать на защите.** Открыть `forum/queries.py`, показать тесты
`forum/tests/test_q_queries.py` (`test_sql_contains_or_and_not`), в shell
напечатать `str(qs.query)` — видно `OR`/`NOT`. Для `F` честно сказать: «В
проекте не встречается, но синтаксис по нашим моделям такой».

### 16. Миксины (Mixins) в Django и DRF

**Определение.** Миксин — небольшой класс с готовым поведением, который не
предназначен для самостоятельного использования и «подмешивается» через
множественное наследование (MRO слева направо). В Django: `LoginRequiredMixin`
для CBV, `ContextMixin`; в DRF: `ListModelMixin`, `CreateModelMixin`,
`RetrieveModelMixin`, `UpdateModelMixin`, `DestroyModelMixin`. `GenericAPIView`
даёт `get_queryset`/`get_serializer`, а combination миксинов даёт конкретные
методы `list/create/destroy`.

**Примеры в проекте.**

```python
# forum/views.py, строки 175-180
class PostViewSet(
    ListModelMixin, CreateModelMixin, DestroyModelMixin, GenericViewSet
):
    ...
```

`TopicViewSet` использует готовую комбинацию `ReadOnlyModelViewSet` =
`ListModelMixin + RetrieveModelMixin + GenericViewSet`. В админке
`TopicAdmin(ExportMixin, SimpleHistoryAdmin)` (`forum/admin.py`, строка 30) —
ещё два миксина/класса: экспорт XLSX и история изменений.

**Где показать на защите.** Показать объявления классов в `views.py` и
`admin.py`, объяснить, почему `PostViewSet` не `ModelViewSet`:(update-методы
не нужны, поэтомуmq взять только три миксина.

### 17. Базовая настройка админки

**Определение.** Админка настраивается в `admin.py` приложения. Регистрация:
`admin.site.register(Model, ModelAdmin)` или декоратор `@admin.register(Model)`.
`ModelAdmin` задаёт поведение списка и формы. Метод `__str__` модели определяет
подпись объекта в списках, выпадающих списках FK и в заголовке формы; без него
видно `Category object (1)`.

**Примеры в проекте.** `forum/admin.py`:

```python
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")

@admin.register(Topic)
class TopicAdmin(ExportMixin, SimpleHistoryAdmin):
    resource_class = TopicExportResource
    formats = [base_formats.XLSX]

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "topic", "owner", "body")
```

`__str__` в `forum/models.py`: `Category` возвращает `self.name`, `Topic` —
`self.title`, `Post` — `f"{self.owner.username}: {self.topic.title}"`.

**Где показать на защите.** Открыть `/admin/`, войти как `admin/admin12345`,
показать списки `Категории/Темы/Сообщения` и подписи объектов; открыть
`forum/admin.py`.

### 18. Настройка списка и формы: `list_display`, `search_fields`, `list_filter`, `fieldsets`, `@admin.display`

**Определение.** `list_display` — колонки списка (поля, Methods администратора,
`__str__`); `search_fields` — поля поиска (`icontains`, `category__name` — по
связи); `list_filter` — фильтры справа; `fieldsets` — группировка полей формы с
заголовками и CSS-классами (`collapse`); `readonly_fields` — поля только для
чтения; `@admin.display(description=..., ordering=...)` подписывает
вычисляемое поле и делает его сортируемым.

**Примеры в проекте.** `forum/admin.py`, `TopicAdmin`:

```python
list_display = ("id", "title", "category", "is_closed", "pinned",
                "moderated", "created_at", "posts_count")
search_fields = ("title", "category__name")
list_filter = ("category", "is_closed", "pinned", "moderated")
fieldsets = (
    ("Основное", {"fields": ("title", "category")}),
    ("Состояние", {"fields": ("is_closed", "pinned", "moderated")}),
    ("Служебное", {"fields": ("created_at",), "classes": ("collapse",)}),
)
readonly_fields = ("created_at",)

@admin.display(description="Сообщений", ordering="posts_total")
def posts_count(self, obj):
    return getattr(obj, "posts_total", obj.posts.count())
```

**Где показать на защите.** В `/admin/forum/topic/` показать колонку
«Сообщений», поиск по названию категории, фильтр по категории, затем форму темы
со свёрнутым блоком «Служебное». Тесты — `forum/tests/test_admin_scenarios.py`.

### 19. Связанные записи в админке: `ModelAdmin.inlines`, Tabular vs Stacked

**Определение.** Inline позволяет редактировать дочерние записи прямо на
странице родителя. `TabularInline` отображает их таблицей (компактно, одна
строка на запись), `StackedInline` — «стопкой» блоков формы (больше места,
удобно для длинных форм). Атрибут `extra` задаёт число пустых форм,
`fields` — набор полей, `fk_name` — имя внешнего ключа, если их несколько.

**Примеры в проекте.** `forum/admin.py`:

```python
class PostInline(admin.TabularInline):
    model = Post
    extra = 0
    fields = ("owner", "body")

@admin.register(Topic)
class TopicAdmin(ExportMixin, SimpleHistoryAdmin):
    inlines = [PostInline]
```

То есть на странице темы можно сразу добавить/удалить сообщения; `extra=0`
убирает пустые строки. Альтернатива — `admin.StackedInline` с тем же набором
атрибутов.

**Где показать на защите.** Открыть `/admin/forum/topic/<id>/change/`,
показать блок сообщений внизу формы и код `PostInline`.

### 20. Работа с большими связями: `raw_id_fields` и `autocomplete_fields`

**Определение.** По умолчанию Django выводит поле FK выпадающим `<select>` со
всеми строками — при тысячах записей это тормозит и неудобно. `raw_id_fields`
заменяет селект полем ID с кнопкой поиска (маленький popup).
`autocomplete_fields` использует AJAX-подсказки и требует, чтобы у связанной
модели в `ModelAdmin` был объявлен `search_fields`. Оба механизма ускоряют
форму, но не меняют саму связь в БД.

**Примеры в проекте.** В проекте не используются — стоит показать
на нашем же коде как гипотетическую настройку:

```python
# forum/admin.py (демонстрация, в проекте не включено)
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)          # обязательно для autocomplete_fields

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "topic", "owner", "body")
    raw_id_fields = ("topic",)         # или autocomplete_fields = ("topic",)
```

**Где показать на защите.** Сказать честно: «В проекте нет большой проблемы с
связями, поэтому настройка не применялась; если бы `Post` ссылался на тысячи тем —
добавил бы `raw_id_fields` в `PostAdmin`». Показать, где именно в `admin.py`
он появился бы.

---

## Часть 2. Django REST Framework

### 1. REST и ресурс в API

**Определение.** REST (Representational State Transfer) — стиль API, где
сущность моделируется как **ресурс** с адресом-существительным (`/api/topics/`),
а действие задаётся HTTP-методом, а не словом в URL (`/deleteTopic/`). Один
ресурс представлен коллекцией (список) и отдельной карточкой по `id`. Формат
представления — JSON (или Browsable API), статус-код сообщает результат.

**Примеры в проекте.**

- Ресурс «тема»: `GET /api/topics/` — список (ключи `count`, `next`,
  `previous`, `results`), `GET /api/topics/1/` — карточка. Оба отдаёт
  `TopicViewSet` с `TopicSerializer`.
- Ресурс «сообщение»: `GET /api/posts/`, `POST /api/posts/`,
  `DELETE /api/posts/1/` — `PostViewSet`.
- Действия, которые не укладываются в CRUD, сделаны через `@action`, но URL
  всё равно начинается с существительного: `/api/topics/pinned/`,
  `/api/topics/{id}/create-posts/`.

**Где показать на защите.** Открыть `http://127.0.0.1:8000/api/` (DefaultRouter
показывает корень API с обоими ресурсами) и `forum/urls.py`.

### 2. Классы представлений в DRF

**Определение.** `APIView` — базовый класс, methods `get/post/...` вручную.
`GenericAPIView` добавляет `queryset`, `serializer_class`, `get_queryset()`,
`get_serializer()`, пагинацию и фильтрацию. `ViewSet` — набор действий в одном
классе + роутинг. `GenericViewSet` = `ViewSetMixin + GenericAPIView`.
`ModelViewSet` = все CRUD-миксины + `GenericViewSet` (list/retrieve/create/
update/partial_update/destroy).

**Примеры в проекте.**

- `TopicViewSet(ReadOnlyModelViewSet)` — только `list` и `retrieve`; поэтому
  `POST/PUT/PATCH/DELETE` → `405`.
- `PostViewSet(ListModelMixin, CreateModelMixin, DestroyModelMixin,
  GenericViewSet)` — только нужные три операции; `update` намеренно
  отсутствует.
- `get_queryset()` переопределён в `PostViewSet` (фильтр по владельцу),
  `get_permissions()` — в `TopicViewSet` (для `create_posts`).

**Где показать на защите.** Показать объявления классов в `forum/views.py`,
объяснить выбор: «не ModelViewSet, потому что темы доступны только для чтения, а сообщения нельзя
редактировать».

### 3. Автоматический роутинг: `DefaultRouter`, `SimpleRouter`, `register()`, `basename`

**Определение.** Роутер сам строит URL-шаблоны для всех action-методов вьюсета.
`SimpleRouter` создаёт маршруты списка и детальные; `DefaultRouter` дополнительно
даёт корневой `/api/` и поддержку форматов (`.json`). `router.register(prefix,
viewset, basename="...")`: `prefix` — часть URL, `viewset` — класс,
`basename` — основа для имён маршрутов (`<basename>-list`, `<basename>-detail`).
`basename` обязателен, если у вьюсета нет атрибута `queryset` (нельзя вывести
имя модели автоматически); также задаётся явно для читаемых имён `reverse()`.

**Примеры в проекте.** `forum/urls.py`:

```python
router = DefaultRouter()
router.register("topics", TopicViewSet, basename="topic")
router.register("posts", PostViewSet, basename="post")
urlpatterns = router.urls
```

`TopicViewSet` имеет `queryset = Topic.objects.select_related("category")`,
но `basename` указан явно; `PostViewSet` определяет только `get_queryset()` —
для него `basename="post"`` обязателен. Имена `topic-list`, `topic-detail`,
`post-list` проверяются через `reverse()` (см. вопрос 8).

**Где показать на защите.** Открыть `forum/urls.py`, `/api/` в браузере и
Django shell с `reverse("post-list")`.

### 4. Дополнительные действия: `@action`, `detail=True/False`

**Определение.** Декоратор `@action` превращает метод вьюсета в отдельный
маршрут. `detail=False` → маршрут коллекции без `pk` (`/api/topics/pinned/`),
`detail=True` → маршрут конкретного объекта с `pk` (`/api/topics/{pk}/create-posts/`).
Основные параметры: `methods` (по умолчанию `["get"]`), `detail`, `url_path`,
`url_name`, `permission_classes`, `serializer_class`, `pagination_class`.
Внутри detail-действия объект достаётся через `self.get_object()`.

**Примеры в проекте.** `forum/views.py`:

```python
@action(detail=False, methods=["get"])
def pinned(self, request): ...                       # /api/topics/pinned/

@action(detail=False, methods=["get"],
        url_path=r"category/(?P<category_id>\d+)")
def by_category(self, request, category_id=None): ...

@action(detail=False, methods=["get"], url_path="by-query")
def by_query(self, request): ...

@action(detail=True, methods=["post"], url_path="create-posts")
def create_posts(self, request, pk=None):
    topic = self.get_object()
    data = {"topic": topic.pk, "body": request.data.get("body")}
    ...
```

**Где показать на защите.** Показать все четыре action в `forum/views.py` и
тесты `forum/tests/test_topic_actions.py` (`PinnedActionTests`,
`CreatePostsActionTests`).

### 5. `Serializer` vs `ModelSerializer`

**Определение.** Сериализация — перевод модели/объекта в данные for ответа
(JSON), десериализация — проверка и превращение входных данных в объект/словарь
(`is_valid()` → `validated_data` → `save()`). `Serializer` — базовый класс,
поля объявляются вручную, работает с любыми объектами и не привязан к модели.
`ModelSerializer` — подкласс, сам выводит поля из модели, создаёт `create()` и
`update()`, но позволяет объявлять дополнительные поля. `Serializer` лучше,
 когда данных нет в БД (отчёты, внешние API, составные команды);
`ModelSerializer` — для CRUD над моделью.

**Примеры в проекте.** `forum/serializers.py` — оба сериализатора являются
`ModelSerializer`:

```python
class TopicSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Topic
        fields = ("id", "title", "category", "category_name",
                  "is_closed", "pinned", "created_at", "moderated")
        read_only_fields = fields

class PostSerializer(serializers.ModelSerializer):
    body = serializers.CharField(trim_whitespace=False, allow_blank=True)
    topic_title = serializers.CharField(source="topic.title", read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
```

Типы полей: `CharField`, `BooleanField`, `DateTimeField`, `PrimaryKeyRelatedField`
(для `topic`/`category` выводится автоматически), `IntegerField`.

**Где показать на защите.** Открыть `forum/serializers.py`, показать
`source="category.name"` и `read_only_fields = fields` в `TopicSerializer`.

### 6. Настройка и валидация в сериализаторах

**Определение.** `class Meta` задаёт `model` и `fields` (обязательно),
`exclude`, `read_only_fields`. `read_only_fields` запрещает клиенту менять поле
(например, `owner` — ставится сервером). `extra_kwargs` позволяет изменить
настройки автоматически созданных полей без их переопределения, например
`{"body": {"trim_whitespace": False}}`. `validators` — список проверок поля
(`UniqueValidator`, `MaxLengthValidator`, custom callable). `validate_<field>`
проверяет одно поле и возвращает (возможно, изменённое) значение; `validate` —
общая проверка нескольких полей сразу (получает `attrs`). Ошибка поднимается
как `serializers.ValidationError`, при `raise_exception=True` → ответ `400`.

**Примеры в проекте.** `forum/serializers.py`:

```python
class Meta:
    model = Post
    fields = ("id", "topic", "topic_title", "owner", "owner_username", "body")
    read_only_fields = ("id", "owner", "topic_title", "owner_username")

def validate_topic(self, value):
    if value.is_closed:
        raise serializers.ValidationError("Тема закрыта: новые сообщения запрещены.")
    return value

def validate_body(self, value):
    body = value.strip()
    if not body:
        raise serializers.ValidationError("Текст сообщения не может быть пустым.")
    if len(body) > 2000:
        raise serializers.ValidationError("Текст сообщения не должен превышать 2000 символов.")
    return body
```

`extra_kwargs` и `validators` в проекте не используются; вместо `validators`
логика лежит в `validate_body`. Пример `validate()` (демонстрация):

```python
def validate(self, attrs):
    if attrs["topic"].is_closed and attrs["body"].startswith("!"):
        raise serializers.ValidationError("В закрытую тему только обычные сообщения.")
    return attrs
```

**Где показать на защите.** Открыть `forum/serializers.py` и тесты
`forum/tests/test_business_rules.py` (`test_post_in_closed_topic_returns_400_under_topic`,
`test_surrounding_spaces_are_trimmed_on_success`).

### 7. Метод `get_serializer_context()`

**Определение.** DRF автоматически передаёт в сериализатор контекст с
`request`, `view`, `format` (и любыми бэкендами). Сериализатор читает его через
`self.context["request"]`. Переопределять `get_serializer_context()` имеет
смысл, когда нужно добавить данные (текущего пользователя, язык, флаг
режима), а напрямую создавать сериализатор — нужно явно передать тот же
контекст, иначе `self.context` внутри него будет пустым.

**Примеры в проекте.** `forum/views.py`, `create_posts` (строки 165–168):

```python
serializer = PostSerializer(
    data=data,
    context=self.get_serializer_context(),
)
serializer.is_valid(raise_exception=True)
serializer.save(owner=request.user)
```

Здесь сериализатор создаётся вручную (не через `get_serializer()`), поэтому
контекст передаётся явно. В остальных действиях DRF вызывает
`get_serializer()` и контекст подставляет сам. В `PostSerializer` контекст
не читается (владелец приходит из `request.user` в `perform_create`), но при
необходимости можно было бы написать `self.context["request"].user`.

**Где показать на защите.** Показать строки 165–170 в `forum/views.py` и
объяснить, почему `context=` обязателен при ручном создании сериализатора.

### 8. Аутентификация, права и владелец записи

**Определение.** Аутентификация отвечает «кто вы?» (`request.user`),
авторизация — «можно ли вам?» (`permission_classes`). `SessionAuthentication`
берёт пользователя из сессии Django (и требует CSRF для unsafe-методов),
`BasicAuthentication` — из заголовка `Authorization: Basic ...`.
`IsAuthenticated` пускает только вошедших, `AllowAny` — всех. Даже при
правильном доступе нужно ограничивать данные: `get_queryset()` сужает выборку
до своих записей, `perform_create()` подставляет владельца из `request.user`.

**Примеры в проекте.**

- `forum_project/settings.py`, строки 149–156: `SessionAuthentication` +
  `BasicAuthentication`, globally `AllowAny`.
- `TopicViewSet.permission_classes = [AllowAny]`; `get_permissions()` для
  `create_posts` возвращает `[IsAuthenticated()]` (строки 46–58).
- `PostViewSet.permission_classes = [IsAuthenticated]`; `get_queryset()` —
  `Post.objects.select_related("topic", "owner").filter(owner=self.request.user)`;
  `perform_create()` — `serializer.save(owner=self.request.user)` (строки 193–207).
- Результат: `GET /api/posts/` чужого сообщения не показывает, `DELETE` чужого
  → `404` (тест `test_delete_foreign_post_returns_404_and_keeps_row`), а
  аноним → `403`.

**Где показать на защите.** Открыть `settings.py` (REST_FRAMEWORK), затем
`PostViewSet`; показать тесты `test_client_sent_owner_is_ignored` и
`test_user_sees_only_own_posts`.

### 9. Пагинация, фильтрация и сортировка в DRF

**Определение.** `PageNumberPagination` делит выдачу на страницы
(`?page=2`), ответ содержит `count/next/previous/results`. `filter_backends`
подключают механизмы фильтрации: `DjangoFilterBackend` (точные условия через
`filterset_class`), `SearchFilter` (`?search=` по `search_fields`),
`OrderingFilter`. `django-filter` задаёт `FilterSet` с полями и
`lookup_expr`. Стабильная сортировка (`ordering`) обязательна: без неё БД
может вернуть строки в разном порядке на разных страницах — дубли и пропуски.

**Примеры в проекте.**

- `forum/pagination.py`: `StandardResultsSetPagination(PageNumberPagination)`
  с `page_size = 10`, `page_size_query_param = None` (клиент не может изменить
  размер); подключён в `settings.py` как `DEFAULT_PAGINATION_CLASS`, `PAGE_SIZE = 10`.
- `forum/filters.py`: `TopicFilter` с `NumberFilter(field_name="category_id")`,
  `BooleanFilter`, `DateFilter(field_name="created_at", lookup_expr="date__gte")`.
- `TopicViewSet`: `filter_backends = [DjangoFilterBackend, filters.SearchFilter]`,
  `filterset_class = TopicFilter`, `search_fields = ["title"]`.
- Стабильный порядок задан в `Topic.Meta.ordering = ["title", "id"]` — тест
  `PinnedActionTests.test_pinned_list_ordered_by_title_then_id`.

**Где показать на защите.** Выполнить `curl 'http://127.0.0.1:8000/api/topics/?category=1&search=Python&page=1'`
и показать ключи пагинации; открыть `forum/filters.py` и `forum/pagination.py`.

### 10. Тестирование API: `APITestCase`, `APIClient`, тестовая БД, `force_authenticate`

**Определение.** `APITestCase` — подкласс Django `TestCase` с готовым
`self.client` (`APIClient`), умеющим отправлять JSON (`format="json"`).
Тесты выполняются на отдельной тестовой БД: Django создаёт её из миграций,
оборачивает каждый тест в транзакцию и откатывает — поэтому реальные данные
не портятся и тесты изолированы. `force_authenticate(user=...)` подменяет
аутентификацию (аналог `force_login` для обычного `Client`), `enforce_csrf_checks`
по умолчанию выключен. Проверять нужно и статус, и состояние БД: успешный
статус ещё не значит, что запись создана/изменена/удалена правильно.

**Примеры в проекте.** `forum/tests/test_personal_posts_api.py`:

```python
class PostCreateTests(APITestCase):
    def test_valid_create_returns_201_and_owner(self):
        self.client.force_authenticate(user=self.user)
        before = Post.objects.count()
        response = self.client.post(
            "/api/posts/",
            {"topic": self.topic.pk, "body": "Первое сообщение"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), before + 1)
        post = Post.objects.get(pk=response.data["id"])
        self.assertEqual(post.owner, self.user)
```

Также `test_delete_foreign_post_returns_404_and_keeps_row` проверяет, что
чужая запись осталась в БД. Всего в `forum/tests/` 16 файлов (191 тест);
запуск: `.venv/bin/python manage.py test`.

**Где показать на защите.** Показать `APITestCase` в любом тесте и выполнить
`.venv/bin/python manage.py test forum.tests.test_personal_posts_api -v 1`;
объяснить, что БД создаётся заново и после тестов удаляется.

---

## Контрольный вопрос (вариант 18): смена категории темы и судьба опубликованных сообщений

**Условие.** Тему переносят из категории «Учёба» в «Практику». Результаты
`GET /api/topics/?category=1` и `?category=2` меняются, но уже опубликованные
посты сохраняют `post.topic_id` и остаются в теме. Почему?

**Объяснение.**

1. Категория хранится **в строке темы**: `Topic.category_id` ( FK в
   `forum/models.py`, `on_delete=models.PROTECT`). Фильтр `?category=N`
   (`TopicFilter.category = NumberFilter(field_name="category_id")`) сравнивает
   именно `Topic.category_id`. После `UPDATE topic SET category_id=2` тема
   перестаёт попадать в `?category=1` и начинает попадать в `?category=2`.
2. У `Post` вообще нет поля `category_id` — есть только `topic_id`
   (`Post.topic`, `on_delete=models.PROTECT`). Сообщение привязано к теме, а не
   к категории. Смена `Topic.category_id` — это обычный UPDATE одной строки
   `Topic`; `Topic.pk` не меняется, значит `Post.topic_id` остаётся прежним.
   **Никакого каскада нет**: `CASCADE` стоит только на `Post.owner`, а
   `PROTECT` на `Topic.category` и `Post.topic` запрещает *удаление* родителя,
   но не запрещает *переназначение* категории. Строки `Post` не обновляются и
   не удаляются (`UPDATE post` — ноль).
3. `django-simple-history` (`Topic.history`) добавит новую запись: в истории
   будут старое и новое значение категории.

**Пример в ORM (Django shell):**

```python
>>> from forum.models import Category, Topic, Post
>>> from django.contrib.auth import get_user_model
>>> study = Category.objects.create(name="Учёба")        # допустим, id=1
>>> practice = Category.objects.create(name="Практика")  # допустим, id=2
>>> user = get_user_model().objects.get(username="anna")
>>> topic = Topic.objects.create(title="Отладка тестов", category=study)
>>> post = Post.objects.create(topic=topic, owner=user, body="Опубликовано")
>>> topic.pk, topic.category_id, post.topic_id
(5, 1, 5)
>>> Topic.objects.filter(pk=topic.pk).update(category=practice)   # 1 строка UPDATE
1
>>> topic.refresh_from_db()
>>> topic.category_id, post.topic_id
(2, 5)                       # категория темы сменилась, post.topic_id — нет
>>> Topic.objects.filter(category_id=1).values_list("title", flat=True)
<QuerySet []>
>>> Topic.objects.filter(category_id=2).values_list("title", flat=True)
<QuerySet ['Отладка тестов']>
>>> Post.objects.filter(topic_id=topic.pk).values_list("body", flat=True)
<QuerySet ['Опубликовано']>
>>> topic.history.count()
2
```

**Пример через API:**

```bash
# до переноса
curl 'http://127.0.0.1:8000/api/topics/?category=1'
# {"count": 1, "results": [{"id": 5, "title": "Отладка тестов", "category": 1,
#                           "category_name": "Учёба", ...}]}
curl 'http://127.0.0.1:8000/api/topics/?category=2'
# {"count": 0, "results": []}

# перенос (через ORM или админку: Topic.category = Практика; topic.save())

# после переноса
curl 'http://127.0.0.1:8000/api/topics/?category=1'
# {"count": 0, "results": []}
curl 'http://127.0.0.1:8000/api/topics/?category=2'
# {"count": 1, "results": [{"id": 5, "title": "Отладка тестов", "category": 2,
#                           "category_name": "Практика", ...}]}
curl 'http://127.0.0.1:8000/api/topics/5/'
# category = 2, category_name = "Практика"
curl -u anna:anna12345 'http://127.0.0.1:8000/api/posts/'
# в results тот же пост: topic = 5, topic_title = "Отладка тестов", body = "Опубликовано"
```

`category_name` в ответе берётся через `source="category.name"` в
`TopicSerializer` — поэтому он сразу показывает новую категорию, хотя в
`Post` ничего не менялось.

**Где показать на защите.** В Django shell выполнить приведённый сценарий,
затем `curl` для `?category=1/2`, затем открыть `/admin/forum/topic/5/history/`
(журнал `SimpleHistoryAdmin`) и показать, что пост по-прежнему виден в
`/admin/forum/post/`. Итоговая фраза: «Категория — атрибут темы, пост ссылается
на тему; переназначение категории меняет только `topic.category_id`, каскад
здесь не вызывается, `PROTECT` защищает от удаления, а не от переноса».
