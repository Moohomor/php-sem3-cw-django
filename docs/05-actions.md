# 05. Действия ViewSet (`@action`)

Помимо стандартных `list`/`retrieve`, `TopicViewSet` добавляет четыре
метода с декоратором `@action` (файл [`forum/views.py`](../forum/views.py)).
В этом документе подробно разобраны два ключевых:

- `pinned` — `detail=False`, только чтение закреплённых тем;
- `create_posts` — `detail=True`, создание сообщения в теме из URL.

Два других (`by_category`, `by_query`) разобраны в
[04-filtering-and-q.md](04-filtering-and-q.md) как способы фильтрации.

## 1. Что такое `detail` в `@action`

```python
@action(detail=False, methods=["get"])
def pinned(self, request): ...

@action(detail=True, methods=["post"], url_path="create-posts")
def create_posts(self, request, pk=None): ...
```

- `detail=False` — действие над **коллекцией**; URL `/api/topics/pinned/`
  (без id), метод не получает `pk`.
- `detail=True` — действие над **одним объектом**; URL
  `/api/topics/{pk}/create-posts/`, метод получает `pk` и может вызвать
  `self.get_object()`.

`url_path` задаёт сегмент URL. По умолчанию имя метода заменяется на
дефис (`create_posts` → `create-posts`), но здесь `url_path="create-posts"`
задан явно.

## 2. `pinned` — `detail=False`

```python
@action(detail=False, methods=["get"])
def pinned(self, request):
    queryset = self.filter_queryset(self.get_queryset()).filter(pinned=True)
    return self._paginated_topics(queryset)
```

Разбор по шагам:

1. `self.get_queryset()` — базовый набор `Topic.objects.select_related("category")`.
2. `self.filter_queryset(...)` — применяет `DjangoFilterBackend` и
   `SearchFilter`. Поэтому `/api/topics/pinned/?search=python` тоже
   работает: поиск и фильтры сохраняются.
3. `.filter(pinned=True)` — оставляет только закреплённые.
4. `self._paginated_topics(queryset)` — общий помощник, который отдаёт
   страницу DRF с ключами `count/next/previous/results`.

Свойства:

- **Публично** — `get_permissions` для `pinned` не меняет политику, значит
  `AllowAny`.
- **Закрытые темы не исключаются** — фильтр только по `pinned`
  (`test_closed_pinned_topic_is_included`).
- **Порядок** — по `title`, затем `id` (из `Meta.ordering`).

Пример (seed): закреплённые id 1, 3, 7, 11.

```http
GET /api/topics/pinned/
```

```json
{
  "count": 4,
  "next": null,
  "previous": null,
  "results": [
    { "id": 3,  "title": "Django REST framework",   "pinned": true, "is_closed": false, "category_name": "Практика" },
    { "id": 11, "title": "Python в анализе данных", "pinned": true, "is_closed": false, "category_name": "Обсуждения" },
    { "id": 1,  "title": "Python для начинающих",    "pinned": true, "is_closed": false, "category_name": "Учёба" },
    { "id": 7,  "title": "Тестирование API",        "pinned": true, "is_closed": false, "category_name": "Практика" }
  ]
}
```

(Поля сокращены для наглядности; полный ответ — в [03](03-api.md#43-действие-закреплённые-get-apitopicspinned).)

### Помощник `_paginated_topics`

```python
def _paginated_topics(self, queryset):
    page = self.paginate_queryset(queryset)
    if page is not None:
        return self.get_paginated_response(
            self.get_serializer(page, many=True).data
        )
    return Response(self.get_serializer(queryset, many=True).data)
```

Он одинаково пагинирует `pinned`, `by_category` и `by_query`, поэтому у
всех трёх действий формат ответа совпадает со списком `/api/topics/`.

## 3. `create_posts` — `detail=True`

```python
@action(detail=True, methods=["post"], url_path="create-posts")
def create_posts(self, request, pk=None):  # pylint: disable=unused-argument
    topic = self.get_object()
    data = {"topic": topic.pk, "body": request.data.get("body")}
    serializer = PostSerializer(
        data=data,
        context=self.get_serializer_context(),
    )
    serializer.is_valid(raise_exception=True)
    serializer.save(owner=request.user)
    return Response(serializer.data, status=201)
```

Разбор:

1. `self.get_object()` — берёт тему по `pk` из URL. Если темы нет →
   `404`. Если тема недоступна по правам → соответствующая ошибка.
2. `data = {"topic": topic.pk, "body": request.data.get("body")}` — тема
   **жёстко берётся из URL**. Даже если клиент пришлёт `"topic": 999`, это
   поле не читается (`request.data.get("body")` — только `body`).
3. `PostSerializer(...)` — тот же сериализатор, что и в `PostViewSet`,
   поэтому валидация идентична (см. раздел 4).
4. `serializer.is_valid(raise_exception=True)` — при ошибке DRF сам
   вернёт `400` с ключами (`topic`/`body`).
5. `serializer.save(owner=request.user)` — автор из текущего пользователя.
6. `Response(..., status=201)` — успех `201 Created`.

Пример:

```http
POST /api/topics/1/create-posts/
Authorization: Basic anna:anna12345
Content-Type: application/json

{"body": "Через действие"}
```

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

Приоритет URL над телом проверяется тестом
`test_client_sent_topic_is_ignored`.

## 4. Общая валидация: `PostSerializer.validate_topic`

Оба маршрута — `/api/posts/` (через `PostViewSet`) и
`/api/topics/{id}/create-posts/` — используют один и тот же
`PostSerializer`. Поэтому правило «нельзя писать в закрытую тему»
срабатывает одинаково.

```python
def validate_topic(self, value):
    if value.is_closed:
        raise serializers.ValidationError(
            "Тема закрыта: новые сообщения запрещены."
        )
    return value
```

- `value` — уже разрешённый объект `Topic` (DRF сам достаёт его по
  `topic_id`).
- Если тема закрыта → `ValidationError`, который DRF привязывает к ключу
  `topic`.

Ответ `400` для обоих маршрутов:

```json
{ "topic": ["Тема закрыта: новые сообщения запрещены."] }
```

Это проверяют:
- `test_closed_topic_returns_400_without_extra_row` (`test_personal_posts_api.py`),
- `test_closed_topic_returns_400_without_extra_row` (`test_topic_actions.py`),
- `SharedValidationTests` (`test_topic_actions.py`) — «одинаково
  невалидный/валидный payload на обоих маршрутах».

Полный разбор трёх бизнес-правил — в [09-business-rules.md](09-business-rules.md).

## 5. Права: `get_permissions`

```python
def get_permissions(self):
    if self.action == "create_posts":
        return [IsAuthenticated()]
    return [permission() for permission in self.permission_classes]
```

- `self.action` — имя выполняемого метода (`"list"`, `"retrieve"`,
  `"pinned"`, `"by_category"`, `"by_query"`, `"create_posts"`).
- Для `create_posts` требуется аутентификация: автор сообщения берётся из
  `request.user`, аноним его не имеет.
- Для всех остальных действий — `AllowAny` (из
  `permission_classes = [AllowAny]`).

Проверки:

- `test_anonymous_create_returns_403_without_row` — `create-posts` без
  входа → `403`, запись не появляется.
- `test_guest_gets_pinned_list_with_200` — `pinned` доступен гостю.

## 6. Сводка по четырём действиям

| Действие | `detail` | Метод | URL | Права | Ответ |
|----------|:--------:|-------|-----|-------|-------|
| `pinned` | `False` | GET | `/api/topics/pinned/` | гость | 200, страница |
| `by_category` | `False` | GET | `/api/topics/category/<id>/` | гость | 200, страница |
| `by_query` | `False` | GET | `/api/topics/by-query/` | гость | 200, страница / 400 |
| `create_posts` | `True` | POST | `/api/topics/<pk>/create-posts/` | авторизован | 201 / 400 / 403 / 404 |

См. также [pydoc: forum.views](pydoc/forum.views.html) и
[pydoc: forum.serializers](pydoc/forum.serializers.html).

Дальше: [06. История изменений](06-history.md).
