# 06. История изменений (django-simple-history)

Задача: «при изменении темы сохранять историю и показывать старые/новые
значения в админке». Реализовано библиотекой `django-simple-history`
(`requirements.txt`: `django-simple-history==3.13.0`).

## 1. Настройка библиотеки

1. **Приложение** в `INSTALLED_APPS` (`forum_project/settings.py`):

   ```python
   INSTALLED_APPS = [
       ...
       "simple_history",
       ...
   ]
   ```

2. **Middleware** в конце списка `MIDDLEWARE`:

   ```python
   "simple_history.middleware.HistoryRequestMiddleware",
   ```

   Оно на каждом запросе кладёт текущего пользователя в
   `request.user`, чтобы библиотека записала его как автора изменения
   (`_history_user`).

3. **Подключение к модели** в `forum/models.py`:

   ```python
   from simple_history.models import HistoricalRecords

   class Topic(models.Model):
       history = HistoricalRecords()
       ...
   ```

4. **Миграция** `forum/migrations/0002_historicaltopic.py` создаёт таблицу
   `forum_historicaltopic` и модель `HistoricalTopic`.

## 2. Что создаёт `HistoricalRecords`

- Менеджер `Topic.history` (объект `HistoricalManager`).
- Модель `HistoricalTopic` со всеми полями `Topic` + служебными:

| Поле | Тип | Смысл |
|------|-----|-------|
| `history_id` | `AutoField` PK | id записи истории |
| `history_date` | `DateTimeField` | когда произошло изменение |
| `history_type` | `CharField(choices=+,~,-)` | `+` создание, `~` изменение, `-` удаление |
| `history_user` | FK на User, `SET_NULL` | кто изменил |
| `history_change_reason` | `CharField(null=True)` | причина (не используется) |

- `id` в `HistoricalTopic` — **не** PK, а обычное индексированное поле
  (PK у исторической записи — `history_id`). Поэтому у одной темы много
  строк истории с одинаковым `id`.

`Meta.ordering = ("-history_date", "-history_id")` — новые записи сверху.

## 3. Админка: `SimpleHistoryAdmin`

В `forum/admin.py`:

```python
from simple_history.admin import SimpleHistoryAdmin

@admin.register(Topic)
class TopicAdmin(ExportMixin, SimpleHistoryAdmin):
    ...
```

Наследование от `SimpleHistoryAdmin` добавляет на страницу темы кнопку
**«История»** (History) и маршрут:

- `/admin/forum/topic/<id>/history/` — список версий;
- `/admin/forum/topic/<id>/history/<history_id>/` — просмотр конкретной
  версии.

Страница истории доступна только сотрудникам (`is_staff`) с правом
изменять тему.

## 4. Как вручную увидеть старые/новые значения

1. Запустите сервер и войдите в админку как `admin / admin12345`:
   `http://127.0.0.1:8000/admin/`.
2. Откройте **Темы** → выберите тему, например «Python для начинающих»
   (id=1) → **Изменить**.
3. Поменяйте поле **Заголовок**, например на «Python для новичков», и
   нажмите **Сохранить**.
4. Нажмите кнопку **История** (или откройте напрямую
   `http://127.0.0.1:8000/admin/forum/topic/1/history/`).

Таблица истории содержит колонки:

| Колонка | Что показывает |
|---------|----------------|
| Object | ссылка на версию (`<id>`), ведёт на `/history/<history_id>/` |
| Date/time | когда изменено |
| Comment | тип изменения: `Created` / `Changed` / `Deleted` |
| Changed by | пользователь из `_history_user` (например `admin`) |
| Change reason | причина (пусто) |
| Changes | построчный diff **`старое` → `новое`** |

В колонке **Changes** для изменённого заголовка будет строка вида:

```text
title: Python для начинающих → Python для новичков
```

Так проверяющий видит и старое, и новое значение прямо в админке.

## 5. ORM-примеры (`manage.py shell`)

```bash
.venv/bin/python manage.py shell
```

```python
from forum.models import Topic

topic = Topic.objects.get(pk=1)

# Все версии, новые сверху
topic.history.all()
# <QuerySet [<HistoricalTopic: Python для начинающих (2030-... ~)>, ...]>

# Сколько версий
topic.history.count()          # 1 (только создание), растёт при правках

# Самая свежая версия
latest = topic.history.first()
latest.history_type            # '+' при создании, '~' при изменении
latest.title                   # текущее (на момент версии) значение
latest.history_date            # дата/время
latest.history_user            # кто изменил (или None)

# Старая версия
previous = topic.history.all()[1]
previous.title                 # прежний заголовок

# Изменяем и атрибутируем автора (как это делает middleware в запросе)
from django.contrib.auth import get_user_model
admin = get_user_model().objects.get(username="admin")
topic.title = "Python для новичков"
topic._history_user = admin
topic.save()

topic.history.count()          # было 1, стало 2
topic.history.first().title    # 'Python для новичков'
topic.history.all()[1].title   # 'Python для начинающих'
```

> В тестах и shell пользователь задаётся через `_history_user` (публичный
> документированный хук библиотеки). В реальном HTTP-запросе это делает
> `HistoryRequestMiddleware` автоматически.

## 6. Тесты истории

Файл [`forum/tests/test_history.py`](../forum/tests/test_history.py):

| Класс | Что проверяет |
|-------|---------------|
| `TopicHistoryAvailabilityTests` | у `Topic` есть менеджер `history`; таблица истории создана миграцией (`test_historical_table_exists_after_migrations`) |
| `TopicHistoryCreationTests` | создание даёт 1 запись, `history_type="+"`, есть `history_date` и `title` |
| `TopicHistoryUpdateTests` | изменение заголовка добавляет версию (`count==2`), `history_type="~"`, атрибуция `history_user`, старые/новые значения `title` и `is_closed`, сохранение без запроса не падает |
| `TopicAdminHistoryPageTests` | `/admin/forum/topic/<id>/history/` открывается (`200`) и содержит заголовок темы |

Имена ключевых тестов:

- `test_topic_exposes_history_manager`
- `test_create_adds_single_history_entry`
- `test_title_update_history_values` (старое `«Старая тема»`, новое
  `«Обновлённая тема»`)
- `test_title_update_history_user_attribution`
- `test_history_page_is_available`

## 7. Схема потока записи истории

```mermaid
sequenceDiagram
  participant U as Пользователь (admin)
  participant MW as HistoryRequestMiddleware
  participant A as TopicAdmin (SimpleHistoryAdmin)
  participant M as Topic.save()
  participant H as HistoricalTopic

  U->>A: меняет title, жмёт «Сохранить»
  A->>MW: запрос идёт через middleware
  MW->>M: request.user → _history_user
  A->>M: save()
  M->>H: INSERT версии (history_type='~')
  U->>A: открывает /admin/forum/topic/<id>/history/
  A-->>U: список версий со diff старых/новых значений
```

См. также [pydoc: forum.models](pydoc/forum.models.html) и
[pydoc: forum.admin](pydoc/forum.admin.html).

Дальше: [07. Экспорт в XLSX](07-export.md).
