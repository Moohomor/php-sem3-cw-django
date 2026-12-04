# 02. Модель данных

Модели описаны в [`forum/models.py`](../forum/models.py). Их три:
`Category`, `Topic`, `Post`, плюс автоматически созданная историческая
модель `HistoricalTopic` (см. [06-history.md](06-history.md)).

## 1. ER-диаграмма

```mermaid
erDiagram
  CATEGORY ||--o{ TOPIC : "1..* содержит (related_name topics)"
  TOPIC ||--o{ POST : "1..* содержит (related_name posts)"
  USER ||--o{ POST : "1..* пишет (related_name forum_posts)"
  CATEGORY {
    BigAutoField id PK
    CharField name "max 100, unique"
  }
  TOPIC {
    BigAutoField id PK
    CharField title "max 200"
    BooleanField is_closed "default False"
    BooleanField pinned "default False"
    BooleanField moderated "default False"
    DateTimeField created_at "auto_now_add"
    BigAutoField category_id FK
  }
  POST {
    BigAutoField id PK
    TextField body "max 2000"
    BigAutoField topic_id FK
    BigAutoField owner_id FK
  }
  USER {
    ... стандартная django.contrib.auth.User ...
  }
```

Связи словами:

- **Category 1 → \* Topic.** У категории много тем, у темы ровно одна
  категория (`ForeignKey`). Обратное имя — `category.topics`.
- **Topic 1 → \* Post.** У темы много сообщений, у сообщения ровно одна
  тема. Обратное имя — `topic.posts`.
- **User 1 → \* Post.** У пользователя много сообщений, у сообщения один
  автор. Обратное имя — `user.forum_posts`.

> Связи «многие ко многим» (M2M) в модели **нет**: тема относится ровно к
> одной категории. Это важно для вопроса «а тема с двумя категориями?» —
> такого случая в этой модели быть не может (см. [04](04-filtering-and-q.md)).

## 2. `Category`

```python
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Название")

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self):
        return self.name
```

| Поле | Тип | Ограничения | Смысл |
|------|-----|-------------|-------|
| `id` | `BigAutoField` | PK, автоинкремент | Идентификатор |
| `name` | `CharField` | `max_length=100`, `unique=True` | Название категории, уникально на уровне БД |

- `unique=True` → попытка вставить две «Учёба» даст `IntegrityError`
  (проверяется `test_name_is_unique`).
- `__str__` возвращает название — так категория выглядит в админке и в
  выпадающих списках.
- `Meta.ordering = ["name", "id"]`: сначала по названию, при равенстве —
  по id. Гарантирует стабильный порядок.

## 3. `Topic`

```python
class Topic(models.Model):
    history = HistoricalRecords()
    title = models.CharField(max_length=200, verbose_name="Заголовок")
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT,
        related_name="topics", verbose_name="Категория",
    )
    is_closed = models.BooleanField(default=False, verbose_name="Закрыта")
    pinned = models.BooleanField(default=False, verbose_name="Закреплена")
    moderated = models.BooleanField(default=False, verbose_name="Модерируется")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        ordering = ["title", "id"]
        verbose_name = "Тема"
        verbose_name_plural = "Темы"
```

| Поле | Тип | Ограничения | Смысл |
|------|-----|-------------|-------|
| `id` | `BigAutoField` | PK | Идентификатор |
| `title` | `CharField` | `max_length=200` | Заголовок темы |
| `category` | `ForeignKey(Category)` | `on_delete=PROTECT`, `related_name="topics"` | Категория темы |
| `is_closed` | `BooleanField` | `default=False` | Закрыта ли тема (нельзя писать) |
| `pinned` | `BooleanField` | `default=False` | Закреплена ли (вверху / отдельный список) |
| `moderated` | `BooleanField` | `default=False` | Прошла ли модерацию |
| `created_at` | `DateTimeField` | `auto_now_add=True` | Дата/время создания, ставится при первом сохранении |
| `history` | `HistoricalRecords` | — | Менеджер истории `Topic.history` |

- `auto_now_add=True` — поле заполняется один раз при `create()` и потом
  не перезаписывается при `save()`. В seed-команде дата задаётся отдельным
  `UPDATE`, потому что через обычный `save()` её не установить.
- `Meta.ordering = ["title", "id"]`: каталог тем отсортирован по заголовку,
  одинаковые заголовки — по id. Это видно в API
  (`test_results_are_sorted_by_title`, `test_duplicate_titles_are_ordered_by_id`).
- `history = HistoricalRecords()` создаёт таблицу `forum_historicaltopic` и
  менеджер `Topic.history` (миграция `0002_historicaltopic`).

## 4. `Post`

```python
class Post(models.Model):
    topic = models.ForeignKey(
        Topic, on_delete=models.PROTECT,
        related_name="posts", verbose_name="Тема",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="forum_posts", verbose_name="Автор",
    )
    body = models.TextField(max_length=2000, verbose_name="Текст сообщения")

    class Meta:
        ordering = ["id"]
        verbose_name = "Сообщение"
        verbose_name_plural = "Сообщения"
        constraints = [
            models.CheckConstraint(condition=~Q(body=""), name="post_body_not_blank"),
        ]
```

| Поле | Тип | Ограничения | Смысл |
|------|-----|-------------|-------|
| `id` | `BigAutoField` | PK | Идентификатор |
| `topic` | `ForeignKey(Topic)` | `on_delete=PROTECT`, `related_name="posts"` | Тема сообщения |
| `owner` | `ForeignKey(User)` | `on_delete=CASCADE`, `related_name="forum_posts"` | Автор (ссылка на стандартную модель пользователя) |
| `body` | `TextField` | `max_length=2000` | Текст сообщения |

- `owner` ссылается на `settings.AUTH_USER_MODEL` — так правильно, потому
  что проект не «зашивает» конкретную модель пользователя.
- `Meta.ordering = ["id"]`: сообщения идут в порядке добавления.
- `CheckConstraint post_body_not_blank`: на уровне БД запрещает пустую
  строку `body=""`. Проверяется `test_check_constraint_rejects_empty_body`.

## 5. `on_delete`: почему `PROTECT` и `CASCADE`

`on_delete` определяет, что делать со связанными строками при удалении
«родителя».

```mermaid
flowchart LR
  C[Category] -->|PROTECT<br/>нельзя удалить категорию с темами| T[Topic]
  T -->|PROTECT<br/>нельзя удалить тему с сообщениями| P[Post]
  U[User] -->|CASCADE<br/>удаление пользователя удаляет его сообщения| P
```

- **`Category → Topic`: `PROTECT`.** Категория с темами — значимые данные;
  случайное удаление категории не должно утащить темы. При попытке
  удалить категорию `ProtectedError` (тест
  `test_deleting_category_with_topics_is_protected`).
- **`Topic → Post`: `PROTECT`.** Аналогично: удалять тему с сообщениями
  нельзя без явного решения. Тест
  `test_deleting_topic_with_posts_is_protected`.
- **`User → Post`: `CASCADE`.** Сообщения принадлежат пользователю; если
  учётную запись удаляют, её сообщения тоже удаляются (тест
  `test_deleting_user_cascades_posts`). Здесь `CASCADE` логичен: анонимные
  «осиротевшие» сообщения не нужны.

## 6. `Meta.ordering` — зачем это нужно

`ordering` задаёт **порядок по умолчанию** для `Model.objects.all()` и для
любых выборок без явного `order_by`. Это критично для пагинации: без
стабильного порядка записи могли бы «прыгать» между страницами.

| Модель | `ordering` | Практический эффект |
|--------|------------|---------------------|
| `Category` | `["name", "id"]` | Категории по алфавиту |
| `Topic` | `["title", "id"]` | Каталог тем по заголовку, дубли — по id |
| `Post` | `["id"]` | Сообщения в порядке добавления |

## 7. `CheckConstraint post_body_not_blank`

```python
constraints = [
    models.CheckConstraint(condition=~Q(body=""), name="post_body_not_blank"),
]
```

Это ограничение **на уровне базы данных** (попадает в SQL как `CHECK`).
Оно страхует от пустой строки даже в обход API — например, из `manage.py
shell`. В сочетании с валидацией сериализатора
(`validate_body`, см. [09](09-business-rules.md)) получается два рубежа:
быстрый (400 в API) и последний (IntegrityError в БД).

## 8. Историческая модель `HistoricalTopic`

`HistoricalRecords()` автоматически создаёт модель `HistoricalTopic`
(миграция [`0002_historicaltopic.py`](../forum/migrations/0002_historicaltopic.py)).
У неё есть все поля `Topic` плюс служебные:

| Поле | Смысл |
|------|-------|
| `history_id` | PK записи истории |
| `history_date` | Когда произошло изменение |
| `history_type` | `+` создание, `~` изменение, `-` удаление |
| `history_user` | Кто изменил (`_history_user`) |
| `history_change_reason` | Причина изменения (не используется) |

`Meta.ordering = ("-history_date", "-history_id")` — свежие записи сверху.
Подробности — в [06-history.md](06-history.md).

## 9. Демо-данные (`seed_demo`)

Команда `forum/management/commands/seed_demo.py` создаёт:

- **3 пользователя**: `admin / admin12345` (суперпользователь), `anna /
  anna12345`, `boris / boris12345`;
- **3 категории**: `Учёба`, `Практика`, `Обсуждения`;
- **12 тем** (таблица ниже);
- **4 сообщения**: anna→«Python для начинающих», anna→«Python advanced»,
  boris→«Python для начинающих», boris→«Тестирование API».

Все даты заданы в 2030 году (будущее относительно защиты), чтобы фильтр
`since` был наглядным.

### 12 тем

| ID | Заголовок | Категория | Закрыта | Закреплена | Модерируется | Дата создания |
|----|-----------|-----------|:-------:|:----------:|:------------:|---------------|
| 1 | Python для начинающих | Учёба | – | **да** | да | 2030-01-10 |
| 2 | Python advanced | Практика | – | – | да | 2030-02-01 |
| 3 | Django REST framework | Практика | – | **да** | – | 2030-03-05 |
| 4 | Python и базы данных | Учёба | **да** | – | да | 2030-01-20 |
| 5 | FastAPI или Django | Практика | – | – | да | 2030-04-01 |
| 6 | Git для команды | Учёба | – | – | да | 2030-02-15 |
| 7 | Тестирование API | Практика | – | **да** | да | 2030-05-01 |
| 8 | Docker с нуля | Практика | – | – | – | 2030-05-10 |
| 9 | SQLite или PostgreSQL | Учёба | – | – | да | 2030-06-01 |
| 10 | Книги по Python | Обсуждения | **да** | – | да | 2030-06-10 |
| 11 | Python в анализе данных | Обсуждения | – | **да** | да | 2030-07-01 |
| 12 | Архив форума | Обсуждения | **да** | – | – | 2030-08-01 |

Закреплённые темы: **1, 3, 7, 11** (4 штуки) — это объясняет, почему
`topics_pinned.xlsx` содержит ровно 4 строки (см.
[examples/README.md](examples/README.md)).
Закрытые темы: **4, 10, 12**.
Без модерации: **3, 8, 12**.

Команда идемпотентна: повторный запуск не дублирует данные
(`get_or_create`) и переустанавливает пароли демо-пользователей.

## 10. Обход связей в обе стороны (`manage.py shell`)

```bash
.venv/bin/python manage.py shell
```

### Прямые связи (ForeignKey)

```python
from forum.models import Category, Topic, Post

topic = Topic.objects.get(title="Python для начинающих")
topic.category.name        # 'Учёба'  (тема → её категория)
post = Post.objects.first()
post.topic.title           # тема сообщения
post.owner.username        # автор сообщения
```

### Обратные связи (`related_name`)

```python
# category.topics  — все темы категории
cat = Category.objects.get(name="Практика")
[x.title for x in cat.topics.all()]
# ['Django REST framework', 'Docker с нуля', 'FastAPI или Django', 'Python advanced', 'Тестирование API']

# topic.posts — все сообщения темы
topic = Topic.objects.get(title="Python для начинающих")
[x.body for x in topic.posts.all()]
# ['Как установить Python?', 'Советую начать с основ']

# user.forum_posts — все сообщения пользователя
from django.contrib.auth import get_user_model
U = get_user_model()
anna = U.objects.get(username="anna")
[x.body for x in anna.forum_posts.all()]
# ['Как установить Python?', 'Спасибо, помогло']
```

### Через `_set` (если бы `related_name` не был задан)

Для сравнения: без `related_name` Django создаёт `<model>_set`, например
`category.topic_set`. В этом проекте везде задан явный `related_name`
(`topics`, `posts`, `forum_posts`), поэтому имена читаемые.

### Проверка `on_delete` интерактивно

```python
from django.db.models import ProtectedError
cat = Category.objects.get(name="Практика")
try:
    cat.delete()
except ProtectedError as exc:
    print("Нельзя удалить:", exc)
```

Дальше: [03. REST API](03-api.md).
