# 04. Фильтрация, поиск и Q-запросы

Этот документ покрывает требования «фильтры», «поиск» и «фильтрация
четырьмя способами», а также два запроса с объектами `Q`.

## 1. Пять фильтров `TopicFilter`

Файл [`forum/filters.py`](../forum/filters.py). Набор подключён к
`TopicViewSet` через
`filter_backends = [DjangoFilterBackend, filters.SearchFilter]` и
`filterset_class = TopicFilter`. Каждый параметр — независимый фильтр;
несколько параметров пересекаются (логическое «И»).

| Параметр | Класс фильтра | Что делает | Пример |
|----------|---------------|------------|--------|
| `category` | `NumberFilter(field_name="category_id")` | Темы указанной категории, **включая закрытые** | `/api/topics/?category=2` |
| `pinned` | `BooleanFilter(field_name="pinned")` | Закреплённые (`true`) / нет (`false`) | `/api/topics/?pinned=true` |
| `since` | `DateFilter(field_name="created_at", lookup_expr="date__gte")` | Созданные в этот день или позже (включительно) | `/api/topics/?since=2030-06-01` |
| `moderated` | `BooleanFilter(field_name="moderated")` | Модерируемые / нет | `/api/topics/?moderated=true` |
| `is_closed` | `BooleanFilter(field_name="is_closed")` | Открытые (`false`) / закрытые (`true`) | `/api/topics/?is_closed=false` |

Пустое значение (`?category=`) фильтр не применяет; нет совпадений — пустая
страница `200` с `count: 0`.

### Примеры на seed-данных

| URL | count | id тем |
|-----|:-----:|--------|
| `/api/topics/?category=2` (Практика) | 5 | 3, 8, 5, 2, 7 |
| `/api/topics/?pinned=true` | 4 | 3, 11, 1, 7 |
| `/api/topics/?since=2030-06-01` | 4 | 11, 9, 12, 10 |
| `/api/topics/?moderated=true` | 9 | 1, 2, 4, 5, 6, 7, 9, 10, 11 |
| `/api/topics/?is_closed=false` | 9 | 1, 2, 3, 5, 6, 7, 8, 9, 11 |

> `category` не накладывает условие на `is_closed`: тема 4 (закрытая в
> «Учёбе») попадёт в `/api/topics/?category=1`. Это специально проверяется
> тестом `test_category_filter_returns_topics_including_closed`.

## 2. Поиск `SearchFilter` — `?search=`

`search_fields = ["title"]` — поиск идёт **только по заголовку темы**, без
учёта регистра, по подстроке. Название категории в поиск не попадает
(специально проверяется `test_search_matches_title_only`).

```http
GET /api/topics/?search=python
```

На seed-базе находит 5 тем, у которых «python» есть в заголовке:
id **1, 2, 4, 10, 11**:

- Python для начинающих
- Python advanced
- Python и базы данных
- Книги по Python
- Python в анализе данных

Тема «Django REST framework» не попадёт, хотя слово Python есть в названии
категории «Практика»? Нет — здесь нагляднее обратный случай: тема, у
которой в заголовке нет python, не найдётся даже если категория
«Python-категория» (это тест `test_search_python_finds_python_topics`).

`?search=PYTHON` даёт тот же результат (регистронезависимо).

## 3. Комбинация фильтров и поиска

Фильтры `django-filter` и `SearchFilter` комбинируются. Пример:

```http
GET /api/topics/?category=2&is_closed=false&pinned=true
```

На seed: категория «Практика», открытые, закреплённые → id **3, 7**
(count 2, проверено).

## 4. Четыре способа фильтрации

Требование «показать четыре разных способа фильтрации» закрывают четыре
независимых механизма. Они реализованы в разных местах и проверяются
классами из [`forum/tests/test_filter_ways.py`](../forum/tests/test_filter_ways.py).

### Способ 1 — именованный параметр пути `/api/topics/category/<id>/`

```python
@action(detail=False, methods=["get"], url_path=r"category/(?P<category_id>\d+)")
def by_category(self, request, category_id=None):
    queryset = self.get_queryset().filter(category_id=category_id)
    return self._paginated_topics(queryset)
```

- Категория — **часть URL**, а не query-параметр.
- Публично, постранично, закрытые темы включаются.
- Несуществующий id → `200` + пустая страница; нечисловой id (`abc`) не
  совпадает с регуляркой `\d+` → `404`.

```http
GET /api/topics/category/2/
```

Ожидаемо на seed: 5 тем «Практики» (id 3, 8, 5, 2, 7).

### Способ 2 — `DjangoFilterBackend` (набор `TopicFilter`)

```http
GET /api/topics/?category=2&pinned=true
```

Это то же, что «пять фильтров» из раздела 1: бэкенд парсит query-строку и
применяет `TopicFilter`.

### Способ 3 — ручной разбор `request.query_params` `/api/topics/by-query/`

```python
@action(detail=False, methods=["get"], url_path="by-query")
def by_query(self, request):
    queryset = self.get_queryset()
    raw_category = request.query_params.get("category")  # int, иначе 400
    ...
    raw_open = request.query_params.get("open")          # true/1 vs false/0
    raw_moderated = request.query_params.get("moderated")
    ...
```

- Параметры `open` (открытые/закрытые) и `moderated` разбираются вручную,
  в отличие от `TopicFilter`, где такого параметра `open` нет.
- Неизвестные параметры игнорируются; нечисловой `category` → `400`.

```http
GET /api/topics/by-query/?category=1&open=true
```

Ожидаемо: «Учёба», только открытые → id **1, 6, 9** (тема 4 закрыта и
исключена).

### Способ 4 — ограничение по `request.user` (`/api/posts/`)

```python
def get_queryset(self):
    return Post.objects.select_related("topic", "owner").filter(
        owner=self.request.user
    )
```

Здесь фильтр — не параметр запроса, а **текущий пользователь**. Каждый
видит только свои сообщения; чужие для него не существуют (→ `404`).

```http
GET /api/posts/   (Authorization: Basic anna:anna12345)
```

Ожидаемо для `anna`: 2 сообщения (id 1 «Как установить Python?», id 2
«Спасибо, помогло»).

| Способ | Где | Параметр выборки |
|--------|-----|------------------|
| 1 | `TopicViewSet.by_category` | путь `category/<id>` |
| 2 | `DjangoFilterBackend` + `TopicFilter` | query `category/pinned/since/moderated/is_closed` |
| 3 | `TopicViewSet.by_query` | `request.query_params` (`open`, `moderated`, `category`) |
| 4 | `PostViewSet.get_queryset` | `request.user` |

## 5. Два Q-запроса (`forum/queries.py`)

Модуль [`forum/queries.py`](../forum/queries.py) содержит две функции,
демонстрирующие `Q`-объекты и операторы `|`, `&`, `~`.

### 5.1 `pinned_or_recent_open_topics(category_id, since_date)`

```python
def pinned_or_recent_open_topics(category_id, since_date):
    return Topic.objects.filter(
        (Q(pinned=True) | Q(created_at__date__gte=since_date))
        & Q(category_id=category_id)
        & ~Q(is_closed=True)
    )
```

Разберём по скобкам:

1. `(Q(pinned=True) | Q(created_at__date__gte=since_date))` — **`|` (ИЛИ)**:
   тема закреплена **или** создана не раньше `since_date`.
2. `& Q(category_id=category_id)` — **`&` (И)** ограничивает одной
   категорией.
3. `& ~Q(is_closed=True)` — **`~` (НЕ)** исключает закрытые темы
   (`~Q(is_closed=True)` эквивалентно `is_closed=False`).

Итог: «закреплённые **или** свежие **и** нужной категории **и** не
закрытые».

На seed для `category_id=1` («Учёба»), `since_date=2030-03-01`:

| Тема | id | pinned | дата | closed | Итог | Почему |
|------|----|:------:|------|:------:|:----:|--------|
| Python для начинающих | 1 | да | 2030-01-10 | нет | ✅ включена | `Q(pinned=True)` |
| Python и базы данных | 4 | нет | 2030-01-20 | **да** | ❌ исключена | `~Q(is_closed=True)` |
| Git для команды | 6 | нет | 2030-02-15 | нет | ❌ исключена | не закреплена и дата < since |
| SQLite или PostgreSQL | 9 | нет | 2030-06-01 | нет | ✅ включена | `Q(created_at__date__gte=...)` |

Результат: **id 1 и 9**. Тест `test_returns_exact_id_set` в
`QueryOneTests` проверяет ровно это.

### 5.2 `pinned_or_open_moderated_topics(category_id)`

```python
def pinned_or_open_moderated_topics(category_id):
    return Topic.objects.filter(
        (Q(pinned=True) | Q(is_closed=False))
        & Q(category_id=category_id)
        & ~Q(moderated=False)
    )
```

1. `(Q(pinned=True) | Q(is_closed=False))` — **`|`**: закреплённая **или**
   открытая тема.
2. `& Q(category_id=category_id)` — **`&`**: только нужная категория.
3. `& ~Q(moderated=False)` — **`~`**: только прошедшие модерацию
   (`~Q(moderated=False)` = `moderated=True`).

Итог: «(закреплённая или открытая) **и** нужной категории **и**
модерированная».

На seed для `category_id=2` («Практика»):

| Тема | id | closed | moderated | Итог | Почему |
|------|----|:------:|:---------:|:----:|--------|
| Python advanced | 2 | нет | да | ✅ | открыта (`is_closed=False`) + moderated |
| Django REST framework | 3 | нет | **нет** | ❌ | `~Q(moderated=False)` |
| FastAPI или Django | 5 | нет | да | ✅ | открыта + moderated |
| Тестирование API | 7 | нет | да | ✅ | закреплена (`pinned=True`) + moderated |
| Docker с нуля | 8 | нет | **нет** | ❌ | не модерирована |

Результат: **id 2, 5, 7**. (Порядок выдачи внутри `queryset` — по
`Meta.ordering`: 5, 2, 7; для проверки важен набор.)

### Как «читать» логику по операторам

- **`|` (ИЛИ)** расширяет выборку — внутри скобок.
- **`&` (И)** сужает — между скобками и отдельными условиями.
- **`~` (НЕ)** инвертирует одно условие.

Тест `test_sql_contains_or_and_not` дополнительно проверяет, что в
сгенерированном SQL действительно есть `OR` и `NOT`.

## 6. «Ловушка» на защите: тема с двумя категориями

Частый вопрос: «А что будет, если тема одновременно в двух категориях?»
Ответ: **такой ситуации в этой модели быть не может**. Связь
`Topic.category` — это `ForeignKey` (многие-к-одному), а не
`ManyToManyField`. У темы ровно одна категория (`category_id` — одно
число). Чтобы тема была в нескольких категориях, пришлось бы менять
модель на M2M, чего в задании нет.

Поэтому все фильтры `category=<id>` однозначны: тема либо попадает в одну
категорию, либо нет.

См. также [pydoc: forum.filters](pydoc/forum.filters.html) и
[pydoc: forum.queries](pydoc/forum.queries.html).

Дальше: [05. Действия ViewSet](05-actions.md).
