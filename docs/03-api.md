# 03. REST API

Весь API подключён по префиксу `/api/` (`forum_project/urls.py` →
`forum/urls.py`). Маршруты построены `DefaultRouter` из двух вьюсетов:

- `topics` → `TopicViewSet` (`basename="topic"`);
- `posts` → `PostViewSet` (`basename="post"`).

## 1. Полная таблица эндпоинтов

`pk`-адреса роутер формирует сам. Действия `@action` добавляют маршруты
`/api/topics/<url_path>/`.

| Метод | URL | Права | Успех | Ошибки | Назначение | Где обработчик |
|-------|-----|-------|:-----:|--------|-----------|----------------|
| GET | `/api/topics/` | гость | 200 | — | Каталог тем (фильтры + поиск + пагинация) | `TopicViewSet.list` (mixim `ListModelMixin`) |
| GET | `/api/topics/{id}/` | гость | 200 | 404 | Одна тема | `TopicViewSet.retrieve` |
| GET | `/api/topics/pinned/` | гость | 200 | — | Только закреплённые темы | `TopicViewSet.pinned` |
| GET | `/api/topics/category/{id}/` | гость | 200 | 404 (нечисловой id) | Темы одной категории (включая закрытые) | `TopicViewSet.by_category` |
| GET | `/api/topics/by-query/` | гость | 200 | 400 (нечисловой `category`) | Ручная фильтрация `open`/`moderated`/`category` | `TopicViewSet.by_query` |
| POST | `/api/topics/` | — | — | **405** | Создание темы запрещено (read-only) | `TopicViewSet` не имеет `create` |
| PUT/PATCH/DELETE | `/api/topics/{id}/` | — | — | **405** | Изменение/удаление темы запрещено | `ReadOnlyModelViewSet` |
| POST | `/api/topics/{id}/create-posts/` | авторизован | 201 | 400, 403, 404 | Создать сообщение в теме (тема из URL) | `TopicViewSet.create_posts` |
| GET | `/api/posts/` | авторизован | 200 | 403 | Свои сообщения | `PostViewSet.list` |
| POST | `/api/posts/` | авторизован | 201 | 400, 403 | Создать своё сообщение (тема в теле) | `PostViewSet.create` → `perform_create` |
| DELETE | `/api/posts/{id}/` | авторизован | 204 | 403, 404 | Удалить своё сообщение | `PostViewSet.destroy` |
| GET | `/api-auth/login/` | гость | 200 (форма) | — | Вход в browsable API (сессия) | `rest_framework.urls` |

Права:

- `TopicViewSet.permission_classes = [AllowAny]`, но `get_permissions()`
  для действия `create_posts` возвращает `[IsAuthenticated()]`
  (см. [05](05-actions.md)).
- `PostViewSet.permission_classes = [IsAuthenticated]`.
- Глобально в `settings.REST_FRAMEWORK` стоит `AllowAny`, но вьюсеты его
  переопределяют.

> **Почему анонимный запрос получает 403, а не 401?** DRF с
> `SessionAuthentication`/`BasicAuthentication` (без `WWW-Authenticate` для
> сессии) возвращает **403 Forbidden** для неаутентифицированного доступа.
> Это проверяется тестами (`test_anonymous_post_returns_403_and_db_unchanged`).

## 2. Сериализаторы и их поля

### `TopicSerializer` (только чтение)

Файл [`forum/serializers.py`](../forum/serializers.py). Все поля
`read_only_fields = fields`, потому что каталог нельзя менять.

| Поле | Источник | Тип в JSON | Пример |
|------|----------|------------|--------|
| `id` | `Topic.id` | int | `1` |
| `title` | `Topic.title` | str | `"Python для начинающих"` |
| `category` | `Topic.category_id` | int | `1` |
| `category_name` | `source="category.name"` | str | `"Учёба"` |
| `is_closed` | `Topic.is_closed` | bool | `false` |
| `pinned` | `Topic.pinned` | bool | `true` |
| `created_at` | `Topic.created_at` | ISO-8601 str | `"2030-01-10T00:00:00+03:00"` |
| `moderated` | `Topic.moderated` | bool | `true` |

`category_name` — производное поле: в JSON попадает название, а не id.
Это реализовано через `source="category.name"` и `read_only=True`.

### `PostSerializer`

| Поле | Источник | Запись? | Пример |
|------|----------|:-------:|--------|
| `id` | `Post.id` | read-only | `6` |
| `topic` | `Post.topic_id` | **пишется** | `1` |
| `topic_title` | `source="topic.title"` | read-only | `"Python для начинающих"` |
| `owner` | `Post.owner_id` | read-only (ставит сервер) | `2` |
| `owner_username` | `source="owner.username"` | read-only | `"anna"` |
| `body` | `Post.body` | **пишется** | `"Привет"` |

Особенности:

- `body = serializers.CharField(trim_whitespace=False, allow_blank=True)` —
  обрезку пробелов и проверку пустоты делает `validate_body`, а не DRF,
  чтобы вернуть доменное сообщение и сохранить именно обрезанный текст.
- `owner` всегда равен `request.user` (см. `perform_create` и
  `create_posts`), присланный клиентом `owner` игнорируется.
- Валидаторы: `validate_topic` (закрытая тема → ошибка под ключом `topic`)
  и `validate_body` (пусто/длиннее 2000 → ошибка под ключом `body`).
  Разбор — в [09](09-business-rules.md).

## 3. Форма пагинации

Класс `StandardResultsSetPagination` (`forum/pagination.py`):
`page_size = 10`, `page_size_query_param = None` (клиент не может
переопределить размер), `max_page_size = 100`.

Ответ списка всегда имеет четыре ключа:

```json
{
  "count": 12,
  "next": "http://127.0.0.1:8000/api/topics/?page=2",
  "previous": null,
  "results": [ /* до 10 объектов */ ]
}
```

Номер страницы — `?page=N`. При выходе за диапазон DRF вернёт `404`.

## 4. Примеры JSON (реальные ответы с seed-базы)

Ниже — точные ответы, снятые с засеянной базы (`manage.py seed_demo`) в
часовом поясе `Europe/Moscow`. Значения `created_at` в ISO-8601.

### 4.1 Гость: список тем `GET /api/topics/?category=1`

```http
GET /api/topics/?category=1
```

`200 OK`

```json
{
  "count": 4,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 6,
      "title": "Git для команды",
      "category": 1,
      "category_name": "Учёба",
      "is_closed": false,
      "pinned": false,
      "created_at": "2030-02-15T00:00:00+03:00",
      "moderated": true
    },
    {
      "id": 1,
      "title": "Python для начинающих",
      "category": 1,
      "category_name": "Учёба",
      "is_closed": false,
      "pinned": true,
      "created_at": "2030-01-10T00:00:00+03:00",
      "moderated": true
    },
    {
      "id": 4,
      "title": "Python и базы данных",
      "category": 1,
      "category_name": "Учёба",
      "is_closed": true,
      "pinned": false,
      "created_at": "2030-01-20T00:00:00+03:00",
      "moderated": true
    },
    {
      "id": 9,
      "title": "SQLite или PostgreSQL",
      "category": 1,
      "category_name": "Учёба",
      "is_closed": false,
      "pinned": false,
      "created_at": "2030-06-01T00:00:00+03:00",
      "moderated": true
    }
  ]
}
```

Порядок — по `title`, затем `id` (из `Meta.ordering` модели `Topic`).

### 4.2 Гость: одна тема `GET /api/topics/1/`

`200 OK`

```json
{
  "id": 1,
  "title": "Python для начинающих",
  "category": 1,
  "category_name": "Учёба",
  "is_closed": false,
  "pinned": true,
  "created_at": "2030-01-10T00:00:00+03:00",
  "moderated": true
}
```

### 4.3 Действие "закреплённые" `GET /api/topics/pinned/`

`200 OK`. Закреплённые — 4 темы (id 1, 3, 7, 11), порядок по `title`/`id`:

```json
{
  "count": 4,
  "next": null,
  "previous": null,
  "results": [
    { "id": 3,  "title": "Django REST framework",     "category": 2, "category_name": "Практика",    "is_closed": false, "pinned": true, "created_at": "2030-03-05T00:00:00+03:00", "moderated": false },
    { "id": 11, "title": "Python в анализе данных",   "category": 3, "category_name": "Обсуждения",  "is_closed": false, "pinned": true, "created_at": "2030-07-01T00:00:00+03:00", "moderated": true  },
    { "id": 1,  "title": "Python для начинающих",      "category": 1, "category_name": "Учёба",        "is_closed": false, "pinned": true, "created_at": "2030-01-10T00:00:00+03:00", "moderated": true  },
    { "id": 7,  "title": "Тестирование API",          "category": 2, "category_name": "Практика",    "is_closed": false, "pinned": true, "created_at": "2030-05-01T00:00:00+03:00", "moderated": true  }
  ]
}
```

### 4.4 Вход в DRF (сессия) `POST /api-auth/login/`

Форма browsable API шлёт `username` и `password`. Успешный вход
возвращает **302** на `LOGIN_REDIRECT_URL` (по умолчанию
`/accounts/profile/`) и ставит cookie сессии:

```http
POST /api-auth/login/
Content-Type: application/x-www-form-urlencoded

username=anna&password=anna12345
```

```http
HTTP/1.1 302 Found
Location: /accounts/profile/
Set-Cookie: sessionid=...
```

После этого запросы к `/api/posts/` идут с этой cookie. Для скриптов
удобнее **Basic**-аутентификация:

```bash
curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/
```

### 4.5 Создание сообщения — успех `POST /api/posts/`

Авторизован как `anna`, пробелы по краям обрезаются.

```http
POST /api/posts/
Authorization: Basic anna:anna12345
Content-Type: application/json

{"topic": 1, "body": "  Привет  "}
```

`201 Created`

```json
{
  "id": 7,
  "topic": 1,
  "topic_title": "Python для начинающих",
  "owner": 2,
  "owner_username": "anna",
  "body": "Привет"
}
```

> `owner=2` — это `anna`; клиент не присылал `owner`, его подставил
> `perform_create`. Тело сохранено без пробелов (`"Привет"`).

### 4.6 Закрытая тема — `400 Bad Request`

`POST /api/posts/` с `topic=4` (тема «Python и базы данных» закрыта):

```json
{
  "topic": ["Тема закрыта: новые сообщения запрещены."]
}
```

Ошибка привязана к ключу `topic`, потому что её возбуждает
`PostSerializer.validate_topic`. Запись **не** создаётся.

### 4.7 Удаление своего сообщения — `204 No Content`

```http
DELETE /api/posts/7/
Authorization: Basic anna:anna12345
```

`204 No Content`, тело пустое. Чужая запись при этом становится недоступна
(см. ниже).

### 4.8 Удаление чужого сообщения — `404 Not Found`

`boris` пытается удалить сообщение `anna` (id=1):

```json
{
  "detail": "No Post matches the given query."
}
```

Почему 404, а не 403: `PostViewSet.get_queryset()` фильтрует
`Post.objects.filter(owner=request.user)`, поэтому чужой объект просто «не
существует» для этого пользователя. Это защищает от утечки факта
существования чужой записи.

### 4.9 Анонимное создание — `403 Forbidden`

```http
POST /api/posts/
Content-Type: application/json

{"topic": 1, "body": "anon"}
```

```json
{ "detail": "Учетные данные не были предоставлены." }
```

Это ответ `IsAuthenticated` (текст локализован DRF). База не меняется.

### 4.10 Действие создания сообщения `POST /api/topics/1/create-posts/`

Авторизован как `anna`, тема берётся из URL, `body` из тела:

```http
POST /api/topics/1/create-posts/
Authorization: Basic anna:anna12345
Content-Type: application/json

{"body": "Через действие"}
```

`201 Created`

```json
{
  "id": 6,
  "topic": 1,
  "topic_title": "Python для начинающих",
  "owner": 2,
  "owner_username": "anna",
  "body": "Через действие"
}
```

Даже если клиент пришлёт `"topic": 999`, тема всё равно будет из URL
(`request.data.get("body")` + `topic.pk` из `get_object()`).

## 5. Где искать обработчики

- Список/деталь тем — `TopicViewSet` (`ReadOnlyModelViewSet`) в
  [`forum/views.py`](../forum/views.py).
- `pinned`, `by_category`, `by_query`, `create_posts` — методы с
  декоратором `@action` там же.
- Создание/удаление сообщений — `PostViewSet` (миксины
  `ListModelMixin`, `CreateModelMixin`, `DestroyModelMixin`,
  `GenericViewSet`).
- Валидация `topic`/`body` — `PostSerializer` в
  [`forum/serializers.py`](../forum/serializers.py).
- Маршруты — [`forum/urls.py`](../forum/urls.py).

См. также [pydoc: forum.views](pydoc/forum.views.html).

Дальше: [04. Фильтрация и Q-запросы](04-filtering-and-q.md).
