# 10. Тестирование

Проект разрабатывался по принципам **TDD** (test-driven development): сначала
писался падающий тест на требование, затем — минимальная реализация до
зелёного состояния. Об этом прямо говорят docstring тестов, например в
[`test_filter_ways.py`](../forum/tests/test_filter_ways.py): «Тесты
написаны «сначала тест»: способы 1 и 3 на момент написания ещё не
реализованы, поэтому соответствующие классы падают с ответом `404`».

Итог: **191 тест**, все проходят.

## 1. Команда запуска

```bash
# все тесты
.venv/bin/python manage.py test

# один файл
.venv/bin/python manage.py test forum.tests.test_business_rules

# один класс / тест
.venv/bin/python manage.py test forum.tests.test_models.CategoryModelTests
.venv/bin/python manage.py test forum.tests.test_search.TopicSearchTests.test_search_is_case_insensitive

# подробно
.venv/bin/python manage.py test -v 2
```

Ожидаемый результат:

```text
Ran 191 tests in ...
OK
```

## 2. Как тесты работают с базой и аутентификацией

- Наследование от `django.test.TestCase` / `rest_framework.test.APITestCase`.
  Django **создаёт отдельную тестовую БД** (in-memory SQLite для
  SQLite по умолчанию) на время прогона, накатывает миграции и удаляет её
  в конце. Рабочий `db.sqlite3` не трогается.
- Каждый тест обёрнут в транзакцию и откатывается — тесты изолированы.
- `APITestCase` даёт `self.client` (DRF `APIClient`), который умеет
  отправлять JSON (`format="json"`) и читать `response.data`.
- **Аутентификация в тестах:** `self.client.force_authenticate(user=...)`
  подставляет пользователя без пароля/сессий (быстро и без сети);
  `force_login(...)` используется для страниц админки.
- Даты, которые нельзя задать через `auto_now_add`, тесты выставляют
  отдельным `Topic.objects.filter(pk=...).update(created_at=...)` и затем
  `refresh_from_db()`.
- Для проверки экспорта тесты читают XLSX через `openpyxl.load_workbook(io.BytesIO(...))`. 

## 3. Карта тестов: файл → требования курсовой

| Файл | Тестов | Закрываемые пункты ТЗ |
|------|:------:|-----------------------|
| [`test_models.py`](../forum/tests/test_models.py) | 18 | Модели, поля, `related_name`, `on_delete`, `CheckConstraint`, `ordering` |
| [`test_seed_command.py`](../forum/tests/test_seed_command.py) | 5 | Команда `seed_demo`: пользователи/категории/темы/сообщения, идемпотентность |
| [`test_catalog_api.py`](../forum/tests/test_catalog_api.py) | 15 | Публичный каталог `/api/topics/`, read-only, поля, 404/405 |
| [`test_personal_posts_api.py`](../forum/tests/test_personal_posts_api.py) | 15 | Личные сообщения `/api/posts/`: create/list/delete, права, 403/404 |
| [`test_pagination.py`](../forum/tests/test_pagination.py) | 10 | Пагинация по 10, порядок, класс пагинации |
| [`test_topic_filters.py`](../forum/tests/test_topic_filters.py) | 7 | Пять фильтров `TopicFilter`, комбинация |
| [`test_search.py`](../forum/tests/test_search.py) | 6 | Поиск `?search=` по заголовку |
| [`test_filter_ways.py`](../forum/tests/test_filter_ways.py) | 26 | Четыре способа фильтрации (+ фильтры/поиск) |
| [`test_q_queries.py`](../forum/tests/test_q_queries.py) | 12 | Два `Q`-запроса из `queries.py` |
| [`test_topic_actions.py`](../forum/tests/test_topic_actions.py) | 15 | `@action pinned` и `create-posts`, общая валидация |
| [`test_business_rules.py`](../forum/tests/test_business_rules.py) | 18 | Три бизнес-правила на обоих маршрутах |
| [`test_history.py`](../forum/tests/test_history.py) | 13 | `django-simple-history`, история темы, страница в админке |
| [`test_export.py`](../forum/tests/test_export.py) | 16 | Экспорт XLSX, `TopicExportResource`, два действия |
| [`test_admin_registration.py`](../forum/tests/test_admin_registration.py) | 2 | Регистрация трёх моделей в админке |
| [`test_admin_scenarios.py`](../forum/tests/test_admin_scenarios.py) | 13 | Сценарии сотрудника: колонка, поиск, фильтры, fieldsets, inline |
| **Всего** | **191** | |

## 4. Что проверяет каждый класс (кратко)

### `test_models.py`
- `CategoryModelTests` — `__str__`, `unique` (`IntegrityError`), порядок.
- `TopicModelTests` — `__str__`, дефолты, `created_at`, порядок,
  `category.topics`.
- `PostModelTests` — `__str__`, `max_length=2000`, `topic.posts`,
  `user.forum_posts`, порядок, `CheckConstraint`.
- `DeletionBehaviourTests` — `PROTECT` для Category→Topic и Topic→Post,
  `CASCADE` для User→Post.

### `test_catalog_api.py`
- `TopicListReadTests` — гость получает список, ключи пагинации, поля и их
  типы, `category_name`.
- `TopicDetailReadTests` — деталь, те же поля, 404 для несуществующей.
- `TopicListReadOnlyTests` — `POST` запрещён (405) гостю и авторизованному,
  БД не меняется.
- `TopicDetailReadOnlyTests` — `PUT`/`PATCH`/`DELETE` → 405, тема цела.

### `test_personal_posts_api.py`
- `PostCreateTests` — 201 и `owner`, поля ответа, подмена `owner`
  игнорируется, несуществующая/закрытая тема → 400, аноним → 403.
- `PostListTests` — только свои, пагинация, поля, аноним → 403.
- `PostDeleteTests` — своё → 204, чужое → 404, несуществующее → 404,
  аноним → 403.

### `test_filter_ways.py`
- `NamedPathFilterTests` — `/api/topics/category/<id>/` (6 тестов).
- `FilterSetFilterTests` — `DjangoFilterBackend` (5).
- `QueryParamsActionTests` — `/api/topics/by-query/` (9).
- `RequestUserFilterTests` — `/api/posts/` по `request.user` (5).

### `test_q_queries.py`
- `QueryOneTests` / `QueryTwoTests` — включение/исключение по seed-подобным
  данным, точный набор id, пустая категория, стабильность, SQL с `OR`/`NOT`.

### `test_topic_actions.py`
- `PinnedActionTests` — гость, пагинация, только закреплённые, закрытая
  закреплённая входит, порядок.
- `CreatePostsActionTests` — 201, приоритет темы из URL, аноним 403,
  неизвестная тема 404, закрытая 400, отсутствие/длина `body`.
- `SharedValidationTests` — одинаковые val/id ответы на двух маршрутах.

### `test_business_rules.py`
- `RuleOneOpenTopicTests`, `RuleTwoNonBlankBodyTests`,
  `RuleThreeLengthTests`, `SharedRulesTests` — три правила и их
  единообразие (подробно в [09](09-business-rules.md)).

### `test_history.py`
- Наличие менеджера/таблицы, создание (`+`) и изменение (`~`), атрибуция
  `history_user`, старые/новые значения, страница `/admin/.../history/`.

### `test_export.py`
- `TopicExportResourceTests` — заголовки, строки, форматирование,
  `scope`, пустая выгрузка.
- `AdminExportActionTests` — действия отдают XLSX, только закреплённые,
  пустая БД, страница export.

### `test_admin_scenarios.py`
- `TopicAdminConfigTests` — конфигурация `TopicAdmin` напрямую.
- `AdminPageTests` — реальные HTML-страницы: колонка числа сообщений,
  поиск, фильтры, fieldsets, inline, history.

## 5. Пример «сначала тест» (как читать историю разработки)

В `test_filter_ways.py` docstring модуля фиксирует промежуточное
состояние: способы 1 (`category/<id>/`) и 3 (`by-query/`) ещё не
реализованы и падают с `404`, а 2 и 4 уже проходят. После реализации
действий в `TopicViewSet` тесты стали зелёными. Это и есть TDD-цикл:
красный → код → зелёный.

## 6. Связь с проверкой требований

Каждое требование курсовой прослеживается до теста:

- модель и связи → `test_models.py` + [02](02-data-model.md);
- API → `test_catalog_api.py`, `test_personal_posts_api.py` + [03](03-api.md);
- фильтры/поиск/Q → `test_topic_filters.py`, `test_search.py`,
  `test_filter_ways.py`, `test_q_queries.py` + [04](04-filtering-and-q.md);
- действия → `test_topic_actions.py` + [05](05-actions.md);
- история → `test_history.py` + [06](06-history.md);
- экспорт → `test_export.py` + [07](07-export.md);
- админка → `test_admin_scenarios.py` + [08](08-admin.md);
- бизнес-правила → `test_business_rules.py` + [09](09-business-rules.md).

Дальше: [11. Локальный запуск и Docker](11-local-and-docker.md).
