# 13. Чек-лист приёмки курсовой работы (пункты 1.1–17)

Этот документ — пошаговая инструкция для человека, который **впервые видит проект**.
Для каждого пункта задания указаны: точная команда или адрес, ожидаемый результат,
файл с реализацией и типичная ошибка. Все числа, id и заголовки ниже относятся
к базе, созданной в **Шаге 0** (`seed_demo`). Если вы меняли данные руками,
вернитесь к Шагу 0 — иначе цифры не совпадут.

Обозначения:

- `curl ...` выполняется **во втором терминале**, пока в первом работает `runserver`;
- `-u anna:anna12345` — Basic-аутентификация (самый простой способ войти из консоли);
- `➜` отделяет ожидаемый результат от команды;
- ссылки вида `[03-api.md](03-api.md)` ведут к подробному объяснению в документации.

---

## Шаг 0. Чистая база и запуск (делается один раз перед всеми проверками)

Рабочая директория — корень репозитория (каталог, где лежит `manage.py`). Сначала приведём состояние «как после чистой копики репозитория»: никаких локальных правок и старой базы.

Linux / macOS:

```bash
cd ~/php-sem3-cw-django

# 1. Виртуальное окружение и зависимости
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Чистая база: схема + демо-данные
rm -f db.sqlite3
python manage.py migrate
python manage.py seed_demo

# 3. Сервер (держим запущенным в этом терминале)
python manage.py runserver
```

Windows (PowerShell):

```powershell
cd C:\Users\USER\Documents\php-sem3-cw-django

# 1. Виртуальное окружение и зависимости
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt

# 2. Чистая база: схема + демо-данные
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python manage.py migrate
python manage.py seed_demo

# 3. Сервер (держим запущенным в этом терминале)
python manage.py runserver
```

> В таблицах ниже команды записаны как `.venv/bin/python` (вызов без активации venv). В Windows это `.venv\Scripts\python.exe`, а после активации venv в любой ОС можно писать просто `python`: `python manage.py migrate`.

`seed_demo` должен напечатать:

```text
Демонстрационные данные готовы.
Пользователей: 3
Категорий: 3
Тем: 12
Сообщений: 4

Учётные данные:
  admin / admin12345
  anna / anna12345
  boris / boris12345
```

Демо-пользователи:

| Логин | Пароль | Роль |
|-------|--------|------|
| `admin` | `admin12345` | суперпользователь, вход в `/admin/` |
| `anna` | `anna12345` | обычный пользователь, вход в API |
| `boris` | `boris12345` | обычный пользователь, вход в API |

Адреса (все на `http://127.0.0.1:8000`):

| Что | URL |
|-----|-----|
| Каталог тем | `/api/topics/` |
| Одна тема | `/api/topics/1/` |
| Админка | `/admin/` |
| Вход в browsable API | `/api-auth/login/` |

Команда идемпотентна: повторный `seed_demo` не дублирует строки и
переустанавливает пароли. Полные демо-данные — в
[02-data-model.md, §9](02-data-model.md#9-демо-данные-seed_demo).

---

## 1. Модели, сериализаторы и API

### 1.1. Модели и миграции

| Проверка | Команда | Ожидаемый результат | Где в коде |
|----------|---------|---------------------|------------|
| Миграции применены | `.venv/bin/python manage.py showmigrations forum` | `forum` + `[X] 0001_initial` и `[X] 0002_historicaltopic` | `forum/migrations/0001_initial.py`, `forum/migrations/0002_historicaltopic.py` |
| Три модели на месте | `.venv/bin/python manage.py shell -c "from forum.models import Category, Topic, Post; print(Category.objects.count(), Topic.objects.count(), Post.objects.count())"` | `3 12 4` | `forum/models.py`: `Category`, `Topic`, `Post` |
| Демо-данные | `.venv/bin/python manage.py seed_demo` | 3 пользователя, 3 категории, 12 тем, 4 сообщения | `forum/management/commands/seed_demo.py` |

**Частая ошибка:** запускать `seed_demo` до `migrate` или забыть
удалить старую базу (`rm -f db.sqlite3` в Linux/macOS,
`Remove-Item -Force db.sqlite3` в PowerShell) — тогда в базе останутся
старые данные и id будут другие. Если в `showmigrations` нет `[X]`,
миграции не применены.

### 1.2. Каталог доступен без входа

| Проверка | Команда / URL | Ожидаемый результат | Где в коде |
|----------|---------------|---------------------|------------|
| Список гостем | `curl -i http://127.0.0.1:8000/api/topics/` | `200 OK`; ключи `count`, `next`, `previous`, `results`; `count: 12`, в `results` 10 тем, `next` не `null`. Первая тема `id=3` «Django REST framework», десятая `id=12` «Архив форума» | `forum/views.py`: `TopicViewSet.list`; `forum/pagination.py` |
| Одна тема гостем | `curl http://127.0.0.1:8000/api/topics/1/` | `200 OK`, `{"id": 1, "title": "Python для начинающих", "category": 1, "category_name": "Учёба", "is_closed": false, "pinned": true, ...}` | `forum/serializers.py`: `TopicSerializer` |
| Неизвестный id | `curl -i http://127.0.0.1:8000/api/topics/999/` | `404 Not Found` | `TopicViewSet.retrieve` |
| Гость не может менять каталог | `curl -i -X POST -H "Content-Type: application/json" -d '{"title":"Новая тема"}' http://127.0.0.1:8000/api/topics/` | `405 Method Not Allowed` | `TopicViewSet` — `ReadOnlyModelViewSet` |
| То же авторизованным | `curl -i -u anna:anna12345 -X POST -H "Content-Type: application/json" -d '{"title":"Новая тема"}' http://127.0.0.1:8000/api/topics/` | `405` — каталог read-only и для вошедших | `forum/views.py:26` |
| PUT/PATCH/DELETE темы | `curl -i -u anna:anna12345 -X DELETE http://127.0.0.1:8000/api/topics/1/` | `405`, тема не удалена | `ReadOnlyModelViewSet` |

**Частая ошибка:** забыть завершающий `/` — `/api/topics` даст redirect/404 вместо
списока. `405` («метод не поддерживается») — правильный ответ для попытки
изменить каталог, это **не** `403`.

### 1.3. Личные сообщения: create / list / delete

| Проверка | Команда | Ожидаемый результат | Где в коде |
|----------|---------|---------------------|------------|
| Создание | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "  Привет  "}' http://127.0.0.1:8000/api/posts/` | `201 Created`; `{"id": 5, "topic": 1, "topic_title": "Python для начинающих", "owner": 2, "owner_username": "anna", "body": "Привет"}`. Пробелы обрезаны, `owner` подставлен сервером | `forum/views.py`: `PostViewSet.perform_create`; `forum/serializers.py` |
| Свой список | `curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/` | `200 OK`, `count: 2`, id `1` «Как установить Python?» и `2` «Спасибо, помогло» (плюс созданный вами) | `PostViewSet.get_queryset()` |
| Удаление своего | `curl -i -u anna:anna12345 -X DELETE http://127.0.0.1:8000/api/posts/5/` | `204 No Content`, тело пустое (id 5 — созданный вами; можно удалить и seed-запись id 2) | `PostViewSet.destroy` |
| Чужое удаление | `curl -i -u boris:boris12345 -X DELETE http://127.0.0.1:8000/api/posts/1/` | `404 Not Found`, `{"detail": "No Post matches the given query."}`; запись anna осталась | `PostViewSet.get_queryset()` фильтрует по `owner=request.user` |
| Без входа | `curl -i -X POST -H "Content-Type: application/json" -d '{"topic":1,"body":"anon"}' http://127.0.0.1:8000/api/posts/` | `403 Forbidden`, `{"detail": "Учетные данные не были предоставлены."}`, база не меняется | `permission_classes = [IsAuthenticated]` |

Проверить состояние базы можно так:

```bash
.venv/bin/python manage.py shell -c "from forum.models import Post; print([(p.id, p.owner.username, p.body) for p in Post.objects.all()])"
```

`➜` на чистой базе до ваших созданий: `[(1, 'anna', 'Как установить Python?'), (2, 'anna', 'Спасибо, помогло'), (3, 'boris', 'Советую начать с основ'), (4, 'boris', 'Тесты экономят время')]`.

**Частая ошибка:** ждать `403` при обращении к чужой записи — правильный ответ
`404`: чужой объект для пользователя «не существует». Присланный клиентом
`"owner"` игнорируется. Подробнее — [03-api.md, §4](03-api.md#4-примеры-json-реальные-ответы-с-seed-базы).

---

## 2. Бизнес-правило и автоматические тесты

### 2.1. Валидация: писать можно только в открытую тему

| Проверка | Команда | Ожидаемый результат | Где в коде |
|----------|---------|---------------------|------------|
| Допустимо | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "Сообщение в открытую тему"}' http://127.0.0.1:8000/api/posts/` | `201`, запись создана | `forum/serializers.py`: `validate_topic` |
| Нарушение | `curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 4, "body": "Попытка в закрытую тему"}' http://127.0.0.1:8000/api/posts/` | `400`, `{"topic": ["Тема закрыта: новые сообщения запрещены."]}`; число записей не выросло | `Topic` id 4 «Python и базы данных» имеет `is_closed=True` |
| Читать закрытую тему можно | `curl -i http://127.0.0.1:8000/api/topics/4/` | `200`, `"is_closed": true` | `TopicViewSet.retrieve` |
| То же правило через действие | `curl -i -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "Попытка"}' http://127.0.0.1:8000/api/topics/4/create-posts/` | `400`, тот же ключ `topic` | `forum/views.py`: `create_posts` использует тот же сериализатор |

**Частая ошибка:** ожидать `403`/`404` вместо `400` — это ошибка **данных**, а не
прав доступа. Закрытие темы запрещает писать, но не читать и не удалять её из каталога.

### 2.2. Четыре автоматических теста через тестовый клиент DRF

| Сценарий критерия приёмки | Точная команда | Ожидаемый результат |
|---------------------------|----------------|---------------------|
| Корректный POST вошедшего → 201, одна запись, верный владелец | `.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_valid_create_returns_201_and_owner` | `Ran 1 test ... OK`; внутри: `status == 201`, `Post.objects.count() == before + 1`, `post.owner == user` |
| Нарушение правила → 400, лишней записи нет | `.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_closed_topic_returns_400_without_extra_row` | `Ran 1 test ... OK`; `status == 400`, ключ `topic`, счётчик не вырос, старая запись цела |
| POST без входа → 403, БД не меняется | `.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostCreateTests.test_anonymous_post_returns_403_and_db_unchanged` | `Ran 1 test ... OK`; `status == 403`, `count` прежний |
| Два пользователя, GET первого → 200 только его записи, обе остаются | `.venv/bin/python manage.py test forum.tests.test_personal_posts_api.PostListTests.test_user_sees_only_own_posts` | `Ran 1 test ... OK`; `ids == [first_post.pk]`, `Post.objects.count() == 2` |

Весь набор сразу:

```bash
.venv/bin/python manage.py test
# ➜ Ran 191 tests in ... / OK
```

**Где в коде:** `forum/tests/test_personal_posts_api.py` (классы `PostCreateTests`,
`PostListTests`, `PostDeleteTests`), `forum/tests/test_business_rules.py`,
карта тестов — [10-testing.md](10-testing.md#3-карта-тестов-файл--требования-курсовой).

**Частая ошибка:** пытаться «не испортить рабочую базу» тестами. Django создаёт
**отдельную тестовую БД**, накатывает миграции и удаляет её после прогона —
`db.sqlite3` не трогается. `runserver` для тестов не нужен.

---

## 3. Пагинация по 10

| Проверка | Команда / URL | Ожидаемый результат | Где в коде |
|----------|---------------|---------------------|------------|
| Первая страница | `curl http://127.0.0.1:8000/api/topics/` | `count: 12`, `results`: 10 тем (id `3, 8, 5, 6, 2, 11, 1, 4, 9, 12`), `next` не `null`, `previous: null` | `forum/pagination.py`: `page_size = 10`, `page_size_query_param = None` |
| Вторая страница | `curl http://127.0.0.1:8000/api/topics/?page=2` | `count: 12`, `results`: **2** темы — id `10` «Книги по Python» и id `7` «Тестирование API»; `previous` не `null`, `next: null` | `StandardResultsSetPagination` |
| За границей | `curl -i http://127.0.0.1:8000/api/topics/?page=3` | `404 Not Found` | DRF `PageNumberPagination` |
| Тесты на 11 объектах | `.venv/bin/python manage.py test forum.tests.test_pagination` | `Ran 10 tests ... OK`; `test_count_reports_total_number_of_topics` проверяет `count == 11`, `test_first_page_has_exactly_ten_results` — 10, `test_second_page_has_exactly_one_result` — 1, `test_pages_do_not_repeat_topics` — 11 уникальных id | `forum/tests/test_pagination.py` |

Итого: на seed-базе **12 = 10 + 2**, в тестах намеренно создано **11 = 10 + 1**;
`test_ids_are_unique_and_sorted` и `Meta.ordering = ["title", "id"]` гарантируют,
что записи не «прыгают» между страницами.

**Частая ошибка:** думать, что `?page_size=100` изменит размер страницы —
параметр отключён (`page_size_query_param = None`). Ссылка `next` уже содержит
нужный `?page=2`.

---

## 4. Пять фильтров и комбинация

Базовый адрес: `http://127.0.0.1:8000/api/topics/`. Фильтры можно складывать —
результат пересекается (логическое «И»).

| URL | `count` | id тем (порядок по заголовку) |
|-----|:-------:|-------------------------------|
| `?category=2` (Практика) | **5** | 3, 8, 5, 2, 7 |
| `?pinned=true` | **4** | 3, 11, 1, 7 |
| `?since=2030-06-01` | **4** | 11, 9, 12, 10 |
| `?moderated=true` | **9** | 5, 6, 2, 11, 1, 4, 9, 10, 7 |
| `?is_closed=false` | **9** | 3, 8, 5, 6, 2, 11, 1, 9, 7 |
| `?category=2&pinned=true` (комбинация) | **2** | 3, 7 |
| `?category=999` (нет совпадений) | **0** | `results: []`, код `200` |

Пример вызова:

```bash
curl "http://127.0.0.1:8000/api/topics/?category=2&pinned=true"
# ➜ count: 2, results: id 3 «Django REST framework», id 7 «Тестирование API»
```

**Где в коде:** `forum/filters.py` — `TopicFilter` (`category`, `pinned`, `since`,
`moderated`, `is_closed`); `forum/views.py` — `filter_backends` и `filterset_class`;
подробности — [04-filtering-and-q.md, §1](04-filtering-and-q.md#1-пять-фильтров-topicfilter).

**Частая ошибка:** ожидать, что `category` исключает закрытые темы. Нет:
`?category=1` возвращает 4 темы, включая закрытую id 4. `since` — включительно и
сравнивает **дату** (2030-06-01 попадает); пустое значение `?category=` фильтр не
применяет. Нет совпадений → `200` с пустым `results`, а не `404`.

---

## 5. Поиск по части заголовка

| Проверка | Команда / URL | Ожидаемый результат | Где в коде |
|----------|---------------|---------------------|------------|
| Поиск | `curl "http://127.0.0.1:8000/api/topics/?search=python"` | `count: 5`, id **1, 2, 4, 10, 11**: «Python для начинающих», «Python advanced», «Python и базы данных», «Книги по Python», «Python в анализе данных» | `forum/views.py`: `search_fields = ["title"]`, `filters.SearchFilter` |
| Регистронезависимость | `curl "http://127.0.0.1:8000/api/topics/?search=PYTHON"` | те же 5 id | `icontains` внутри DRF `SearchFilter` |
| Поиск по категории не работает | `curl "http://127.0.0.1:8000/api/topics/?search=Практика"` | `count: 0`, `results: []` — в `search_fields` только `title` | `search_fields = ["title"]` |
| Нет совпадений | `curl "http://127.0.0.1:8000/api/topics/?search=нет-такой-темы"` | `200`, `count: 0`, `results: []` | — |

Тесты: `.venv/bin/python manage.py test forum.tests.test_search` → `Ran 6 tests ... OK`.

**Частая ошибка:** искать по `category_name` или ожидать точного совпадения —
поиск идёт по **подстроке заголовка** без учёта регистра. См. [04-filtering-and-q.md, §2](04-filtering-and-q.md#2-поиск-searchfilter--search).

---

## 6. Действие `@action`: закреплённые темы

| Проверка | Команда / URL | Ожидаемый результат | Где в коде |
|----------|---------------|---------------------|------------|
| Публичный GET | `curl http://127.0.0.1:8000/api/topics/pinned/` | `200`, `count: 4`, id **1, 3, 7, 11**; порядок по заголовку: `3, 11, 1, 7` («Django REST framework», «Python в анализе данных», «Python для начинающих», «Тестирование API») | `forum/views.py`: `TopicViewSet.pinned` (`detail=False`) |
| Фильтр сохраняется | `curl "http://127.0.0.1:8000/api/topics/pinned/?search=python"` | `count: 2`, id `11, 1` | `self.filter_queryset(...)` в `pinned` |
| Закрытые не отсекаются | — (в seed закреплённых закрытых нет) | действие фильтрует только `pinned=True`; закрытая закреплённая тема попала бы в ответ | тест `test_closed_pinned_topic_is_included` |

**Где в коде:** `forum/views.py:70` (`pinned`), helpers `_paginated_topics`;
подробности — [05-actions.md, §2](05-actions.md#2-pinned--detailfalse).

**Частая ошибка:** ждать сортировку по id или `403` для гостя. Порядок —
`Meta.ordering = ["title", "id"]`, доступ открыт всем.

---

## 7. История изменений (django-simple-history)

| Шаг | Действие | Ожидаемый результат | Где в коде |
|-----|----------|---------------------|------------|
| 1 | Открыть `http://127.0.0.1:8000/admin/`, войти как `admin / admin12345` | Главная страница админки | `forum_project/urls.py`: `admin/` |
| 2 | **Темы** → «Python для начинающих» (id 1) → **Изменить** | Форма темы | `forum/admin.py`: `TopicAdmin(SimpleHistoryAdmin)` |
| 3 | Поменять **Заголовок** на `Python для новичков` → **Сохранить** | Запись сохранена | `forum/models.py`: `history = HistoricalRecords()` |
| 4 | Нажать **История** или открыть `http://127.0.0.1:8000/admin/forum/topic/1/history/` | Таблица версий: `Created` и `Changed`, `Changed by = admin`, в колонке **Changes** строка `title: Python для начинающих → Python для новичков` | `forum/migrations/0002_historicaltopic.py`, middleware `HistoryRequestMiddleware` |
| 5 | ORM-проверка: `.venv/bin/python manage.py shell -c "from forum.models import Topic; t=Topic.objects.get(pk=1); print(t.history.count(), t.history.first().title, t.history.all()[1].title)"` | `2 Python для новичков Python для начинающих` | `Topic.history` |

Тесты: `.venv/bin/python manage.py test forum.tests.test_history` → `Ran 13 tests ... OK`.

**Частая ошибка:** править тему из `shell` без `topic._history_user = admin` —
тогда в колонке «Changed by» будет пусто. В HTTP-запросе пользователя подставляет
`HistoryRequestMiddleware`. Адрес истории содержит **id темы**, а не id записи истории.
См. [06-history.md, §4](06-history.md#4-как-вручную-увидеть-старыеновые-значения).

---

## 8. Экспорт в XLSX из админки (базовая проверка)

| Шаг | Действие | Ожидаемый результат | Где в коде |
|-----|----------|---------------------|------------|
| 1 | Войти как `admin / admin12345`, открыть `http://127.0.0.1:8000/admin/forum/topic/` | Список тем с кнопкой **Export** | `forum/admin.py`: `ExportMixin` |
| 2 | Поставить галочку (любую) → действие **«Скачать XLSX: все темы»** → **Выполнить** | Файл `forum_topics_all.xlsx`: 7 колонок + **12** строк данных | `TopicAdmin.export_all_topics_xlsx` |
| 3 | Снова поставить галочку → **«Скачать XLSX: закреплённые темы»** → **Выполнить** | Файл `forum_topics_pinned.xlsx`: те же 7 колонок + **4** строки (id 1, 3, 7, 11) | `TopicAdmin.export_pinned_topics_xlsx` |
| 4 | Сравнить с эталоном | `docs/examples/topics_all.xlsx` (12 строк) и `docs/examples/topics_pinned.xlsx` (4 строки) | [examples/README.md](examples/README.md) |
| 5 | Открыть `http://127.0.0.1:8000/admin/forum/topic/export/` | Встроенная форма экспорта django-import-export, формат XLSX | `formats = [base_formats.XLSX]` |

Колонки в обоих файлах (порядок задаёт `export_order`):
`ID | Категория | Заголовок темы | Дата создания | Статус | Закреплена | Модерация`.

Пример строки: `1 | Учёба | Python для начинающих | 09.01.2030 21:00 | Открыта | Да | Прошла`.

Тесты: `.venv/bin/python manage.py test forum.tests.test_export` → `Ran 16 tests ... OK`.

**Частая ошибка:** не поставить ни одной галочки — Django не выполнит действие.
Выбранные строки **не влияют** на результат: действие выгружает весь форум / все
закреплённые темы. Дата в XLSX сдвинута на −3 ч относительно московской (`2030-01-10`
→ `09.01.2030 21:00`) — это UTC-хранение, а не ошибка; объяснение в
[examples/README.md, §«Про время»](examples/README.md#про-время-в-колонке-дата-создания).

---

## 9. Админка: пять сценариев сотрудника

Вход: `http://127.0.0.1:8000/admin/` → `admin / admin12345`. Все настройки — в
`forum/admin.py`, класс `TopicAdmin`.

| Сценарий | Настройка в `TopicAdmin` | Шаги в UI / ожидаемый результат |
|----------|--------------------------|----------------------------------|
| 1. «Сколько сообщений в теме, не открывая карточку» | `posts_count` + `@admin.display(description="Сообщений", ordering="posts_total")`; `get_queryset()` с `annotate(posts_total=Count("posts"))` | `/admin/forum/topic/` → колонка **«Сообщений»**: у темы 1 — `2`, у темы 7 — `1`, у остальных `0`; клик по заголовку сортирует |
| 2. «Найти тему по слову» | `search_fields = ("title", "category__name")` | Поле поиска → `Python` → 5 тем; `Практика` → 5 тем категории «Практика»; Enter |
| 3. «Отфильтровать по категории и флагам» | `list_filter = ("category", "is_closed", "pinned", "moderated")` | Правая панель **Фильтр**: Категория «Учёба» + Закрыта «Да» → 1 тема (id 4). В URL: `?category__id__exact=1&is_closed__exact=1` |
| 4. «Аккуратно редактировать тему» | `fieldsets` (`Основное`, `Состояние`, `Служебное` с `classes=("collapse",)`) + `readonly_fields = ("created_at",)` | Открыть тему → три блока; «Служебное» свёрнут; `created_at` серый и недоступен для правки |
| 5. «Править сообщения на странице темы» | `PostInline(admin.TabularInline)`, `inlines = [PostInline]`, `extra = 0`, `fields = ("owner", "body")` | На форме темы внизу блок **«Сообщения»**: у темы 1 две строки; можно менять/удалять/добавлять, затем **Сохранить** |

Тесты: `.venv/bin/python manage.py test forum.tests.test_admin_scenarios` → `Ran 13 tests ... OK`;
`forum/tests/test_admin_registration.py` → `Ran 2 tests ... OK`.
Подробнее — [08-admin.md](08-admin.md#7-сопоставление-сценариев-и-настроек-сводка).

**Частая ошибка:** пытаться войти в админку как `anna`/`boris` — они не персонал.
Изменения inline сохраняются только после **Сохранить**. Для сортировки по
вычисляемой колонке `ordering` должен ссылаться на имя аннотации (`posts_total`).

---

## 10. Подготовка к защите: ответы на вопросы со ссылками

Ниже — краткие ответы на контрольный вопрос варианта 18 и типичные вопросы
защиты. Для каждого указан раздел, где разобрано подробно.

| Вопрос | Краткий ответ | Где разобрано |
|--------|---------------|---------------|
| **Контрольный:** сотрудник перенёс тему 1 из «Учёба» в «Практика». Что изменится? | У темы `category_id` станет `2`, `GET /api/topics/1/` вернёт `"category": 2, "category_name": "Практика"`. В `?category=1` темы станет **3** (было 4: 6, 1, 4, 9 → 6, 4, 9); в `?category=2` — **6** (было 5). Уже опубликованные сообщения anna (id 1) и boris (id 3) **останутся**: связь `Post.topic` и `Post.owner` не меняется, они по-прежнему видны своим авторам. Дубликатов категорий у темы быть не может — это `ForeignKey`, не `ManyToManyField`. | [02-data-model.md, §1 и §5](02-data-model.md#5-on_delete-почему-protect-и-cascade), [04-filtering-and-q.md, §6](04-filtering-and-q.md#6-ловушка-на-защите-тема-с-двумя-категориями), [03-api.md, §2](03-api.md#2-сериализаторы-и-их-поля) |
| Чем MTV отличается от MVC? | В Django **View = Controller из MVC**, а роль «отображения» выполняет шаблон или сериализатор (здесь DRF отдаёт JSON). Слои: `forum/models.py` (M), `forum/serializers.py` (T/JSON), `forum/views.py` (V). | [01-architecture.md, §1](01-architecture.md#1-mtv-vs-mvc) |
| Зачем `on_delete=PROTECT` и `CASCADE`? | `Category → Topic` и `Topic → Post`: `PROTECT` — значимые данные нельзя удалить случайно. `User → Post`: `CASCADE` — сообщения удаляемого пользователя удаляются вместе с ним. | [02-data-model.md, §5](02-data-model.md#5-on_delete-почему-protect-и-cascade) |
| Что дают `Q`-объекты? | `|` — ИЛИ внутри скобок, `&` — И, `~` — НЕ. Примеры с результатами — в п. 11 этого чек-листа. | [04-filtering-and-q.md, §5](04-filtering-and-q.md#5-два-q-запроса-forumqueriespy) |
| Почему аноним получает `403`, а чужая запись — `404`? | `IsAuthenticated` → `403`; чужой объект отфильтрован в `get_queryset()` → `404` (не раскрываем существование). | [03-api.md, §1](03-api.md#1-полная-таблица-эндпоинтов), п. 1.3 этого файла |
| Почему `curl` с `-u` не требует CSRF, а браузер — требует? | Basic-аутентификация не использует сессионные cookie; `SessionAuthentication` требует CSRF-токен для POST/PUT/DELETE. | [11-local-and-docker.md, §7](11-local-and-docker.md#7-диагностика-проблем) |

---

## 11. Два сложных запроса с `Q`-объектами

Откройте shell и выполните **по порядку** (база — после Шага 0):

```bash
.venv/bin/python manage.py shell
```

```python
>>> from datetime import date
>>> from forum.queries import (
...     pinned_or_recent_open_topics,
...     pinned_or_open_moderated_topics,
... )

>>> set(pinned_or_recent_open_topics(2, date(2030, 5, 1)).values_list("id", flat=True))
{3, 7, 8}

>>> set(pinned_or_open_moderated_topics(2).values_list("id", flat=True))
{2, 5, 7}
```

Что попало и что нет (категория 2 = «Практика»):

| Запрос | id | Почему включён / исключён |
|--------|----|---------------------------|
| `pinned_or_recent_open_topics(2, 2030-05-01)` | **3** «Django REST framework» | включён: `Q(pinned=True)`, хотя дата 2030-03-05 раньше `since` |
| | **7** «Тестирование API» | включён: и `pinned=True`, и дата ровно 2030-05-01 (граница включительна) |
| | **8** «Docker с нуля» | включён: не закреплена, но дата 2030-05-10 ≥ `since` |
| | **2** «Python advanced» | исключён: не закреплена и дата 2030-02-01 < `since` |
| | **5** «FastAPI или Django» | исключён: не закреплена и дата 2030-04-01 < `since` |
| `pinned_or_open_moderated_topics(2)` | **2** «Python advanced» | включена: открыта (`is_closed=False`) и `moderated=True` |
| | **5** «FastAPI или Django» | включена: открыта и промодерирована |
| | **7** «Тестирование API» | включена: закреплена и промодерирована |
| | **3** «Django REST framework» | исключена: `moderated=False` (`~Q(moderated=False)`) |
| | **8** «Docker с нуля» | исключён: `moderated=False` |

Дополнительно исключаются все темы других категорий (`& Q(category_id=2)`), а в
первом запросе — закрытые темы (`~Q(is_closed=True)`; в категории 2 их нет, но в
категории 1 это была бы тема 4). В `get_queryset()` действует `Meta.ordering`,
поэтому **список** id идёт как `3, 8, 7` и `5, 2, 7`; для проверки набора удобно
использовать `set(...)`, как в командах выше. В сгенерированном SQL есть `OR` и
`NOT` — это проверяет `test_sql_contains_or_and_not`.

Тесты: `.venv/bin/python manage.py test forum.tests.test_q_queries` → `Ran 12 tests ... OK`.

**Где в коде:** `forum/queries.py`, `forum/tests/test_q_queries.py`,
[04-filtering-and-q.md, §5](04-filtering-and-q.md#5-два-q-запроса-forumqueriespy).

**Частая ошибка:** передавать `datetime` вместо `date`; писать
`created_at__gte=date(...)` вместо `created_at__date__gte`; забыть `~Q(...)`, из-за
чего в выборку попадут закрытые/немодерируемые темы.

---

## 12. Три бизнес-правила: валидный и невалидный запрос

Проверка «БД не изменилась» перед каждым невалидным запросом:

```bash
.venv/bin/python manage.py shell -c "from forum.models import Post; print(Post.objects.count())"
# ➜ 4 (плюс созданные вами сообщения)
```

| Правило | Валидный запрос → успех | Невалидный запрос → `400` |
|---------|-------------------------|---------------------------|
| 1. Только открытая тема | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "В открытую тему"}' http://127.0.0.1:8000/api/posts/` → `201` | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 4, "body": "В закрытую тему"}' http://127.0.0.1:8000/api/posts/` → `400`, `{"topic": ["Тема закрыта: новые сообщения запрещены."]}` |
| 2. Непустой текст после `strip()` | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "  Текст  "}' http://127.0.0.1:8000/api/posts/` → `201`, в БД `"Текст"` | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"topic": 1, "body": "   "}' http://127.0.0.1:8000/api/posts/` → `400`, `{"body": ["Текст сообщения не может быть пустым."]}`; без поля `body` → `{"body": ["Обязательное поле."]}` |
| 3. Не длиннее 2000 после `strip()` | `BODY=$(.venv/bin/python -c "print('x'*2000, end='')")`; `curl -u anna:anna12345 -H "Content-Type: application/json" -d "{\"topic\": 1, \"body\": \"$BODY\"}" http://127.0.0.1:8000/api/posts/` → `201`, `len(body) == 2000` | `BODY=$(.venv/bin/python -c "print('x'*2001, end='')")`; тот же `curl` → `400`, `{"body": ["Текст сообщения не должен превышать 2000 символов."]}` |

Тот же невалидный текст через второе создание:

```bash
curl -i -u anna:anna12345 -H "Content-Type: application/json" \
  -d '{"body": "   "}' \
  http://127.0.0.1:8000/api/topics/1/create-posts/
# ➜ 400, ключ body — тема берётся из URL, правила одинаковы
```

После каждого `400` повторите команду подсчёта: число должно быть прежним, а
старые записи — неизменными. Дополнительный рубеж — `CheckConstraint
post_body_not_blank` в БД (`forum/tests/test_models.py::test_check_constraint_rejects_empty_body`).

**Где в коде:** `forum/serializers.py` (`validate_topic`, `validate_body`),
`forum/models.py` (`CheckConstraint`), `forum/tests/test_business_rules.py`,
[09-business-rules.md](09-business-rules.md#5-база-данных-не-меняется-при-ошибке).

**Частая ошибка:** считать длину **до** обрезки — `"  " + 2000 x + "  "` пройдёт
(после `strip()` ровно 2000). Или забыть `-H "Content-Type: application/json"` —
тогда `body` не разберётся как JSON.

---

## 13. Два дополнительных действия `@action`

| Действие | Команда | Ожидаемый результат | Где в коде |
|----------|---------|---------------------|------------|
| GET, `detail=False` | `curl http://127.0.0.1:8000/api/topics/pinned/` | `200`, 4 закреплённые темы (id 1, 3, 7, 11) — см. п. 6 | `forum/views.py`: `pinned` |
| POST, `detail=True` | `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "Через действие", "topic": 999}' http://127.0.0.1:8000/api/topics/1/create-posts/` | `201`; `"topic": 1` (присланный `999` проигнорирован), `"owner": 2`, `"owner_username": "anna"`, `"body": "Через действие"`; id новый (5 на чистой базе, если до этого не создавали сообщения) | `forum/views.py`: `create_posts` |
| Общая валидация | `curl -u anna:anna12345 -d '{"topic": 4, "body": "x"}' -H "Content-Type: application/json" http://127.0.0.1:8000/api/topics/4/create-posts/` | `400`, ключ `topic` — как и для `POST /api/posts/` с `topic=4` | `PostSerializer.validate_topic` |
| Общие права | `curl -i -d '{"body": "anon"}' -H "Content-Type: application/json" http://127.0.0.1:8000/api/topics/1/create-posts/` | `403`, запись не создана | `TopicViewSet.get_permissions()` → `IsAuthenticated` для `create_posts` |
| Приоритет URL | — | Тема всегда берётся из адреса (`self.get_object()`), клиент не может подменить её полем `topic` | тест `test_client_sent_topic_is_ignored` |

Тесты: `.venv/bin/python manage.py test forum.tests.test_topic_actions` → `Ran 15 tests ... OK`;
класс `SharedValidationTests` проверяет одинаковые ответы двух маршрутов.

**Частая ошибка:** отправлять `POST .../create-posts/` без `-u` (будет `403`) или
думать, что `"topic": 999` в теле создаст сообщение в теме 999. См.
[05-actions.md, §3 и §4](05-actions.md#3-create_posts--detailtrue).

---

## 14. Два сценария выгрузки Excel и кастомизация

| | Сценарий A — «Отчёт по всему форуму» | Сценарий B — «Только важные темы» |
|---|---|---|
| **Зачем** | Модератору нужен полный список тем для отчёта | Модератору нужен отдельный файл с закреплёнными обсуждениями |
| **Строки** | Все 12 тем | Только `pinned=True`: id 1, 3, 7, 11 (4 строки) |
| **Колонки** | `ID, Категория, Заголовок темы, Дата создания, Статус, Закреплена, Модерация` | Те же 7 колонок |
| **Кастомизация** | `get_export_queryset()` без `scope`: `select_related("category").order_by("id")`; `dehydrate_*` превращают id в имя категории, дату в `ДД.ММ.ГГГГ ЧЧ:ММ`, флаги в русские подписи | Действие выставляет `request.export_scope = "pinned"`; `get_export_queryset()` добавляет `filter(pinned=True)`, форматирование то же |

Три метода на конкретных строках эталонного файла
[docs/examples/topics_all.xlsx](examples/topics_all.xlsx):

| Метод ресурса | Пример из файла | Что видно |
|---------------|-----------------|-----------|
| `get_export_queryset(request)` | `scope=pinned` → 4 строки (1, 3, 7, 11); без `scope` → 12 | Отбор строк управляется действием админки / параметром `scope` |
| `dehydrate_category_name(topic)` | строка `1 | Учёба | Python для начинающих | ...` | Вместо `category_id=1` написано название «Учёба»; для темы 3 — «Практика» |
| `dehydrate_created_at_human(topic)` | `09.01.2030 21:00` для темы 1, `30.04.2030 21:00` для темы 7 | Дата в формате `ДД.ММ.ГГГГ ЧЧ:ММ` (значение хранится в UTC) |

Остальные `dehydrate_*`: тема 4 → `Закрыта / Нет / Прошла`, тема 3 →
`Открыта / Да / Ожидает`. Готовые файлы: `docs/examples/topics_all.xlsx` (12 строк)
и `docs/examples/topics_pinned.xlsx` (4 строки), описание —
[examples/README.md](examples/README.md#колонки).

**Где в коде:** `forum/resources.py` (`TopicExportResource`), `forum/admin.py`
(`TopicAdmin.get_export_queryset` для встроенной страницы и действия
экспорта), [07-export.md, §4](07-export.md#4-два-сценария-сотрудника).

**Частая ошибка:** сравнивать дату из XLSX с датой из seed напрямую — в файле
сдвиг −3 ч (UTC). Ожидать `True/False` вместо `Да/Нет` и `Прошла/Ожидает`.
На встроенной странице `/admin/forum/topic/export/?scope=pinned` `scope`
читается из `request.GET.get("scope")` методом
`TopicAdmin.get_export_queryset()`, который перед вызовом `ExportMixin`
временно убирает `scope` из GET (иначе `ChangeList` вернёт 500) и затем
фильтрует `pinned=True`. Проверка: GET этого адреса — 200 (форма), после
её отправки скачивается XLSX с 4 закреплёнными темами (id 1, 3, 7, 11;
в порядке заголовков списка). Добавлять `?scope=pinned` к обычному списку
`/admin/forum/topic/` нельзя — там `scope` не фильтр и Django ответит
редиректом `?e=1`.

---

## 15. Статический анализ pylint

```bash
# из корня репозитория; Linux/macOS
source .venv/bin/activate
pylint forum forum_project --fail-under=9
echo $?   # ➜ 0
```

```powershell
# из корня репозитория; Windows (PowerShell)
.venv\Scripts\Activate.ps1
pylint forum forum_project --fail-under=9
$LASTEXITCODE   # ➜ 0
```

Эквивалент без активации: `.venv/bin/pylint forum forum_project --fail-under=9`
(Linux/macOS) или `.venv\Scripts\pylint.exe forum forum_project --fail-under=9`
(Windows).

Ожидаемые признаки успеха:

- последняя строка вывода: `Your code has been rated at 9.95/10`;
- код возврата `0` (порог 9 не нарушен);
- в выводе могут быть информационные `R0801: Similar lines in 2 files`, но
  **нет** сообщений уровня `E` (ошибки).

**Где в коде:** `pyproject.toml` (`[tool.pylint.main]`, `pylint_django`,
`ignore = ["migrations", ".venv", "docs", "staticfiles"]`,
`ignore-paths = ["manage.py"]`); точечные `# pylint: disable=...` с пояснениями;
[12-lint.md, §1](12-lint.md#1-команда-и-результат).

**Частая ошибка:** запускать `pylint` без активированного venv; «поднять» оценку
массовым `disable=R,C,W` — в конфиге таких отключений нет и это было бы
нарушением критерия.

---

## 16. Локальный запуск и Docker

### Локально

Команды из Шага 0:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
rm -f db.sqlite3 && .venv/bin/python manage.py migrate && .venv/bin/python manage.py seed_demo
.venv/bin/python manage.py runserver        # http://127.0.0.1:8000/
.venv/bin/python manage.py test             # 191 тест, OK
```

### Docker

```bash
docker compose up --build                   # собрать образ и поднять сервис
docker compose up --build -d                # в фоне
docker compose logs -f web                  # логи
docker compose down                         # остановить (volume forum_data остаётся)
docker compose down -v                      # остановить и УДАЛИТЬ базу в volume
docker compose up --build                   # migrate + seed_demo выполнятся заново
docker compose exec web python manage.py test
```

Внутри контейнера при старте выполняется
`migrate --noinput && seed_demo && gunicorn forum_project.wsgi:application --bind 0.0.0.0:8000 --workers 2`.
Статика собрана на этапе сборки (`collectstatic`) и раздаётся WhiteNoise.
Приложение: `http://127.0.0.1:8000/`.

**Где в коде:** `requirements.txt`, `Dockerfile`, `docker-compose.yml`,
`forum_project/settings.py` (env `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=*`,
`DJANGO_DB_PATH=/app/data/db.sqlite3`), [11-local-and-docker.md](11-local-and-docker.md#3-запуск-в-docker).

**Частая ошибка:** держать локальный `runserver` и Docker одновременно на порту
8000; вызвать `down` без `-v` и ждать чистую базу; забыть `--build` после изменений
кода; запускать контейнер с `DJANGO_DEBUG=0`, но без `DJANGO_ALLOWED_HOSTS`.

---

## 17. Четыре способа фильтрации записей

| № | Способ | Адрес / команда | Ожидаемый результат | Где в коде |
|---|--------|-----------------|---------------------|------------|
| 1 | Именованный аргумент пути | `curl http://127.0.0.1:8000/api/topics/category/2/` | `200`, `count: 5`, id **3, 8, 5, 2, 7** (включая закрытые; нечисловой id → `404`) | `forum/views.py`: `TopicViewSet.by_category` (`url_path=r"category/(?P<category_id>\d+)"`) |
| 2 | `DjangoFilterBackend` + `FilterSet` | `curl "http://127.0.0.1:8000/api/topics/?category=2&pinned=true"` | `200`, `count: 2`, id **3, 7** | `forum/filters.py`: `TopicFilter`; `forum/views.py`: `filterset_class` |
| 3 | Ручной разбор `request.query_params` | `curl "http://127.0.0.1:8000/api/topics/by-query/?category=2&open=true"` | `200`, `count: 5`, id **3, 8, 5, 2, 7**. Для `?category=1&open=true` — `count: 3`, id **6, 1, 9** (закрытая тема 4 исключена); нечисловой `category` → `400` | `forum/views.py`: `TopicViewSet.by_query` |
| 4 | Отбор по `request.user` | `curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/` | `200`, `count: 2`, id **1, 2** (только anna; чужие id 3, 4 не видны) | `forum/views.py`: `PostViewSet.get_queryset()` |

Тесты: `.venv/bin/python manage.py test forum.tests.test_filter_ways` → `Ran 26 tests ... OK`.
Классы: `NamedPathFilterTests`, `FilterSetFilterTests`, `QueryParamsActionTests`,
`RequestUserFilterTests`. Подробнее — [04-filtering-and-q.md, §4](04-filtering-and-q.md#4-четыре-способа-фильтрации).

**Частая ошибка:** искать `open` среди пяти фильтров `TopicFilter` — его там нет,
этот параметр разбирается вручную в `by_query`. В пути `category/abc/` будет
`404` (регулярка `\d+`), а в `by-query/?category=abc` — `400`.

---

## Итоговая таблица приёмки

| Пункт |Evidence / что показать | Где в коде и документах |
|-------|------------------------|--------------------------|
| 1.1 | `showmigrations forum` → 2 applied; `3 12 4` | `forum/models.py`, `forum/migrations/`, `forum/management/commands/seed_demo.py`, [02-data-model.md](02-data-model.md) |
| 1.2 | `GET /api/topics/` — 200/count 12; `/api/topics/1/` — 200; `999` — 404; POST/PUT/DELETE — 405 | `forum/views.py`, `forum/serializers.py`, `forum/urls.py`, [03-api.md](03-api.md) |
| 1.3 | `POST /api/posts/` — 201; GET — только свои; DELETE — 204/404; аноним — 403 | `forum/views.py` (`PostViewSet`), `forum/serializers.py`, [03-api.md, §4](03-api.md#4-примеры-json-реальные-ответы-с-seed-базы) |
| 2.1 | `topic=1` → 201, `topic=4` → 400 под ключом `topic`, старые строки целы | `forum/serializers.py:validate_topic`, [09-business-rules.md, §2](09-business-rules.md#2-правило-1--только-открытая-тема) |
| 2.2 | 4 поименованных теста зелёные; весь набор — `Ran 191 tests ... OK` | `forum/tests/test_personal_posts_api.py`, `forum/tests/test_business_rules.py`, [10-testing.md](10-testing.md) |
| 3 | Seed: 10 + 2; тесты: 11 → 10 + 1 | `forum/pagination.py`, `forum/models.py` (`Meta.ordering`), `forum/tests/test_pagination.py` |
| 4 | Пять фильтров + `category=2&pinned=true` → 2; пустой результат — 200 | `forum/filters.py`, `forum/tests/test_topic_filters.py`, [04-filtering-and-q.md, §1](04-filtering-and-q.md#1-пять-фильтров-topicfilter) |
| 5 | `?search=python` → 1, 2, 4, 10, 11; `PYTHON` — то же; пустой — 200 | `forum/views.py:search_fields`, `forum/tests/test_search.py` |
| 6 | `GET /api/topics/pinned/` → 4 темы (1, 3, 7, 11) | `forum/views.py:pinned`, `forum/tests/test_topic_actions.py`, [05-actions.md](05-actions.md) |
| 7 | История темы 1: `Python для начинающих → Python для новичков`, `Changed by admin` | `forum/models.py`, `forum/admin.py`, `forum/migrations/0002_historicaltopic.py`, [06-history.md](06-history.md) |
| 8 | `forum_topics_all.xlsx` (12) и `forum_topics_pinned.xlsx` (4), 7 колонок | `forum/resources.py`, `forum/admin.py`, `docs/examples/`, [07-export.md](07-export.md) |
| 9 | Пять UI-сценариев: колонка «Сообщений», поиск, фильтры, fieldsets, inline | `forum/admin.py`, `forum/tests/test_admin_scenarios.py`, [08-admin.md](08-admin.md) |
| 10 | Ответы на 3 вопроса с указаниемMechanisms в проекте | раздел 10 этого файла + ссылки на [01](01-architecture.md), [02](02-data-model.md), [03](03-api.md), [04](04-filtering-and-q.md) |
| 11 | Q-запросы → `{3, 7, 8}` и `{2, 5, 7}`; исключённые строки объяснены | `forum/queries.py`, `forum/tests/test_q_queries.py`, [04-filtering-and-q.md, §5](04-filtering-and-q.md#5-два-q-запроса-forumqueriespy) |
| 12 | По три пары валидный/невалидный + счётчик `Post` не меняется | `forum/serializers.py`, `forum/models.py` (`CheckConstraint`), `forum/tests/test_business_rules.py`, [09](09-business-rules.md) |
| 13 | `pinned` GET и `create-posts` POST; общие 400/403; тема из URL | `forum/views.py:get_permissions/create_posts`, `forum/tests/test_topic_actions.py`, [05](05-actions.md) |
| 14 | Два сценария: 12 и 4 строки; 7 колонок; три `get_export_queryset`/`dehydrate_*` | `forum/resources.py`, `forum/admin.py`, [docs/examples/README.md](examples/README.md), [07](07-export.md) |
| 15 | `pylint forum forum_project --fail-under=9` → `9.95/10`, код 0 | `pyproject.toml`, [12-lint.md](12-lint.md) |
| 16 | Локально `runserver` и `docker compose up --build`, сброс `down -v` | `Dockerfile`, `docker-compose.yml`, [11-local-and-docker.md](11-local-and-docker.md) |
| 17 | Четыре адреса: 5 / 2 / 5 / свои 2 сообщения | `forum/views.py`, `forum/filters.py`, `forum/tests/test_filter_ways.py`, [04-filtering-and-q.md, §4](04-filtering-and-q.md#4-четыре-способа-фильтрации) |

---

## Устранение неполадок

### `403` вместо `404` (и наоборот)

- `403 Forbidden` — вы **не вошли** (`IsAuthenticated`): добавьте
  `-u anna:anna12345`. Сообщение: `Учетные данные не были предоставлены.`
- `404 Not Found` — объект для вас не существует: чужое сообщение
  (`DELETE /api/posts/1/` от `boris`) или несуществующая тема
  (`GET /api/topics/999/`). Свойство изначально спроектировано так, чтобы не
  раскрывать чужие записи.
- `405 Method Not Allowed` — адрес есть, но метод запрещён (изменение каталога).
- `400 Bad Request` — вошли, но нарушили бизнес-правило (закрытая тема, пустой
  или слишком длинный текст).

### CSRF: браузер против `curl`

- В `curl` используйте Basic: `curl -u anna:anna12345 -X POST -H "Content-Type: application/json" -d '{...}' ...`
  — CSRF-токен не нужен.
- В браузере через browsable API работает сессия: войдите через
  `/api-auth/login/`, затем POST — DRF подставит CSRF-токен автоматически.
  При ручном POST из сессии без токена будет `403 CSRF verification failed`.
- **Не** отключайте `CsrfViewMiddleware` «для удобства» — это снижает безопасность.

### Вход через сессию

```bash
curl -i -c cookies.txt -d "username=anna&password=anna12345" \
  http://127.0.0.1:8000/api-auth/login/
# ➜ 302 Found, Location: /accounts/profile/, Set-Cookie: sessionid=...

curl -b cookies.txt http://127.0.0.1:8000/api/posts/    # уже под сессией
```

Для админки вход отдельный: `http://127.0.0.1:8000/admin/` и только `admin`.
`anna`/`boris` — не персонал и в админку не попадут.

### Порт 8000 занят

```text
Error: That port is already in use.
```

```bash
.venv/bin/python manage.py runserver 8001        # API на http://127.0.0.1:8001/
lsof -i :8000 && kill <PID>                      # или остановить процесс
```

В Docker измените проброс в `docker-compose.yml` на `"8001:8000"` и выполните
`docker compose up --build`. Не забудьте: пока запущен локальный сервер, Docker
на том же порту подняться не сможет.

### Сброс базы и Docker-volume

Локально (вернёт все id и счётчики к значениям этого чек-листа):

```bash
rm -f db.sqlite3
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
```

Мягкий вариант (удаляет данные, оставляя файл):

```bash
.venv/bin/python manage.py flush --no-input
.venv/bin/python manage.py seed_demo
```

В Docker:

```bash
docker compose down -v          # удалить volume forum_data
docker compose up --build       # migrate + seed_demo выполнятся заново
docker compose build --no-cache # если нужно пересобрать статику/образ
```

### Статика админки без CSS

Локально при `DEBUG=True` её раздаёт `runserver`. При `DEBUG=0` выполните
`.venv/bin/python manage.py collectstatic --noinput`. В Docker статика уже в
образе и раздаётся WhiteNoise; при необходимости пересоберите образ `--no-cache`.

### Результаты не совпадают с таблицами

Почти всегда это значит, что база не из Шага 0: либо не был удалён `db.sqlite3`,
либо вы создали сообщения/изменили тему (например, в п. 7). Повторите Шаг 0 и
прогоняйте проверки по порядку. Дата в XLSX может отличаться от даты в API на
−3 ч — это UTC, а не расхождение данных (см. [examples/README.md](examples/README.md#про-время-в-колонке-дата-создания)).

---

## Визуальное подтверждение (скриншоты)

Если не хотите проходить всё руками, откройте
[`docs/screenshots/README.md`](screenshots/README.md): там девять снимков
реального браузера с подписями, какой пункт задания подтверждает каждый
файл (каталог, карточка, вход в админку, список с колонкой «Сообщений»,
форма с inline, история «старое → новое», страница экспорта, вход DRF,
поиск `python`). Скриншоты сняты на чистом `seed_demo`; единственное
изменение — заголовок темы 1 для демонстрации истории (п. 7).
