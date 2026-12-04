# 01. Архитектура проекта

Этот документ отвечает на вопросы: что такое MTV и чем он отличается от
MVC, как Django-проект делится на «проект» и «приложение», какой путь
проходит HTTP-запрос и за что отвечает каждый модуль.

## 1. MTV vs MVC

MVC (Model–View–Controller) — общий шаблон разделения ответственности:

- **Model** — данные и правила;
- **View** — отображение;
- **Controller** — обработка ввода и связывание.

Django использует близкий вариант, который называет **MTV**:

| MTV | Расшифровка | В этом проекте |
|-----|-------------|----------------|
| **M** | Model | `forum/models.py`: `Category`, `Topic`, `Post` |
| **T** | Template | HTML-шаблоны. Здесь ихк нет: проект — чистое API. «Шаблонами» выступают JSON, которые строит DRF |
| **V** | View | `forum/views.py`: `TopicViewSet`, `PostViewSet` (это то, что в MVC назвали бы контроллером) |

Что в классическом MVC было «контроллером», в Django/DRF играет **View**
(вьюшка), а роль «view» (отображения) — шаблон или сериализатор. Чтобы не
путаться: **Django View = Controller из MVC**.

```mermaid
flowchart LR
  subgraph MVC["Классический MVC"]
    M1[Model] --- V1[View отображение]
    V1 --- C1[Controller]
  end
  subgraph MTV["Django MTV"]
    M2[Model<br/>models.py] --- T2[Template / JSON<br/>сериализатор]
    T2 --- V2[View<br/>views.py]
  end
  C1 -.соответствует.-> V2
  V1 -.соответствует.-> T2
```

## 2. Проект и приложение

В Django есть два уровня:

- **Проект** (`forum_project/`) — «контейнер»: настройки, корневые URL,
  точки входа WSGI/ASGI. Проектов в системе может быть один, приложений —
  много.
- **Приложение** (`forum/`) — переиспользуемый модуль с моделью предметной
  области: модели, представления, маршруты, миграции, тесты.

`forum_project/settings.py` подключает приложение строкой
`"forum.apps.ForumConfig"` в `INSTALLED_APPS`. `ForumConfig` (в
`forum/apps.py`) задаёт `verbose_name = "Онлайн-форум"` и
`default_auto_field`.

## 3. Путь запроса

Покажем полный путь запроса `GET /api/topics/?category=1` от браузера до
базы и обратно.

```mermaid
flowchart TD
  A[HTTP-запрос<br/>GET /api/topics/?category=1] --> B[WSGI/ASGI<br/>forum_project.wsgi]
  B --> C[Middleware<br/>Security, WhiteNoise, Session,<br/>Auth, CSRF, HistoryRequest]
  C --> D[URL resolver<br/>forum_project/urls.py]
  D -->|prefix api/| E[forum/urls.py<br/>DefaultRouter]
  E -->|topics| F[TopicViewSet.list]
  F --> G[filter_queryset<br/>DjangoFilterBackend + SearchFilter]
  G --> H[get_queryset<br/>Topic.objects.select_related category]
  H --> I[querieset / SQL]
  I --> J[(SQLite<br/>db.sqlite3)]
  J --> K[TopicSerializer<br/>Python obj → JSON dict]
  K --> L[пагинация<br/>StandardResultsSetPagination]
  L --> M[Response JSON<br/>count/next/previous/results]
  M --> A
```

Ключевые шаги:

1. **URL resolver.** `forum_project/urls.py` содержит
   `path("api/", include("forum.urls"))`. Дальше `forum/urls.py` регистрирует
   `DefaultRouter` маршруты `topics` → `TopicViewSet` и `posts` →
   `PostViewSet`.
2. **Выбор метода.** `GET` на коллекцию → `TopicViewSet.list`; `GET` на
   элемент `/api/topics/5/` → `retrieve`.
3. **Фильтрация.** `filter_backends = [DjangoFilterBackend, filters.SearchFilter]`
   применяет `TopicFilter` (параметры `category`, `pinned`, `since`,
   `moderated`, `is_closed`) и поиск `?search=`.
4. **Запрос к БД.** `get_queryset` возвращает
   `Topic.objects.select_related("category")`, что делает `JOIN` и
   экономит запросы при чтении `category.name`.
5. **Сериализация.** `TopicSerializer` превращает объекты `Topic` в
   словари. Поле `category_name` берётся из `source="category.name"`.
6. **Пагинация.** `StandardResultsSetPagination` режет выборку по 10 и
   оформляет ответ (`count`, `next`, `previous`, `results`).

## 4. Модули и их зона ответственности

| Файл | Ответственность | Ключевые объекты |
|------|-----------------|------------------|
| `forum/models.py` | Структура данных | `Category`, `Topic`, `Post`, `HistoricalTopic` |
| `forum/serializers.py` | Преобразование Model ↔ JSON, доменная валидация | `TopicSerializer`, `PostSerializer`, `validate_topic`, `validate_body` |
| `forum/views.py` | Обработка HTTP, права, действия | `TopicViewSet`, `PostViewSet`, `get_permissions`, `create_posts`, `pinned`, `by_category`, `by_query` |
| `forum/filters.py` | Фильтры списка тем | `TopicFilter` |
| `forum/queries.py` | ORM-запросы с `Q`-объектами | `pinned_or_recent_open_topics`, `pinned_or_open_moderated_topics` |
| `forum/resources.py` | Экспорт в XLSX | `TopicExportResource`, `dehydrate_*`, `get_export_queryset` |
| `forum/admin.py` | Админка, экспорт, история, inline | `TopicAdmin`, `CategoryAdmin`, `PostAdmin`, `PostInline` |
| `forum/pagination.py` | Постраничная выдача | `StandardResultsSetPagination` |
| `forum/urls.py` | Маршруты API | `DefaultRouter` |
| `forum/apps.py` | Конфигурация приложения | `ForumConfig` |
| `forum/management/commands/seed_demo.py` | Демо-данные | `Command` |
| `forum/migrations/` | Схема БД | `0001_initial`, `0002_historicaltopic` |
| `forum/tests/` | Тесты | 16 модулей, 191 тест |
| `forum_project/settings.py` | Настройки | `INSTALLED_APPS`, `REST_FRAMEWORK`, `MIDDLEWARE` |
| `forum_project/urls.py` | Корневые маршруты | `admin/`, `api/`, `api-auth/` |

## 5. Диаграмма зависимостей модулей

Стрелка означает «импортирует / использует».

```mermaid
flowchart TD
  urls[forum/urls.py] --> views[forum/views.py]
  views --> serializers[forum/serializers.py]
  views --> filters[forum/filters.py]
  views --> models[forum/models.py]
  serializers --> models
  filters --> models
  queries[forum/queries.py] --> models
  resources[forum/resources.py] --> models
  admin[forum/admin.py] --> models
  admin --> resources
  pagination[forum/pagination.py]
  settings[forum_project/settings.py] -.-> pagination
  rooturls[forum_project/urls.py] --> urls
  rooturls --> admin
  models -. HistoricalRecords .-> simple_history[[django-simple-history]]
  resources -. ModelResource .-> import_export[[django-import-export]]
  admin -. ExportMixin/ SimpleHistoryAdmin .-> import_export
  admin -. SimpleHistoryAdmin .-> simple_history
  views -. ViewSet / @action .-> drf[[Django REST framework]]
  filters -. FilterSet .-> django_filter[[django-filter]]
```

Заметьте направление: всё «сходится» к `forum/models.py`. Модели ничего не
импортируют из остального приложения — это и есть правильная зависимость
«слой данных внизу».

## 6. Настройки проекта (`forum_project/settings.py`)

### 6.1 Переменные окружения

Настройки читаются из окружения с безопасными значениями по умолчанию.
Помощники `_env_bool` и `_env_list` сначала смотрят переменную с префиксом
`DJANGO_`, потом без него.

| Переменная | По умолчанию | Смысл |
|------------|--------------|-------|
| `SECRET_KEY` | небезопасный демо-ключ | Секретный ключ Django |
| `DEBUG` / `DJANGO_DEBUG` | `True` | Режим отладки |
| `ALLOWED_HOSTS` / `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Разрешённые Host (через запятую) |
| `DJANGO_DB_PATH` | `BASE_DIR/db.sqlite3` | Путь к файлу SQLite |

`DEBUG=True` трактуется как истина для значений `1/true/yes/on`.
В Docker (`Dockerfile`, `docker-compose.yml`) выставлены
`DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=*`, `DJANGO_DB_PATH=/app/data/db.sqlite3`.

### 6.2 База данных — SQLite

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DJANGO_DB_PATH", str(BASE_DIR / "db.sqlite3")),
    }
}
```

SQLite выбран для учебного проекта: файл `db.sqlite3` не требует сервера
СУБД. В Docker файл живёт в volume `forum_data` (смонтирован в
`/app/data`), поэтому данные переживают перезапуск контейнера.

### 6.3 Django REST Framework

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_PAGINATION_CLASS": "forum.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 10,
}
```

- Аутентификация: **сессия** (для browsable API и `/api-auth/login/`) и
  **Basic** (удобно для `curl -u admin:admin12345`).
- По умолчанию разрешено всем (`AllowAny`); защищённые вьюсеты
  переопределяют политику (`PostViewSet` требует `IsAuthenticated`).
- Пагинация: глобально 10 записей на страницу, класс определён в
  `forum/pagination.py`.

### 6.4 Middleware и `whitenoise`

`MIDDLEWARE` содержит стандартный набор Django плюс:

- `whitenoise.middleware.WhiteNoiseMiddleware` — сразу после
  `SecurityMiddleware`. Раздаёт собранную статику (`staticfiles/`) прямо из
  процесса приложения без отдельного веб-сервера. Нужен для работы админки
  в контейнере (`collectstatic` вызывается в `Dockerfile`).
- `simple_history.middleware.HistoryRequestMiddleware` — в самом конце.
  Кладёт текущего пользователя в `_history_user`, чтобы `django-simple-history`
  записал, **кто** изменил тему (см. [06-history.md](06-history.md)).

### 6.5 `django-simple-history` и `django-import-export`

Эти библиотеки не настраиваются в `settings.py` отдельными блоками — они
работают через `INSTALLED_APPS` и подключение к моделям/админке:

- `simple_history` в `INSTALLED_APPS` + поле `history =
  HistoricalRecords()` в `Topic` + `SimpleHistoryAdmin` в админке.
- `import_export` в `INSTALLED_APPS` + `ExportMixin` и
  `TopicExportResource` (см. [07-export.md](07-export.md)).

Подробнее о настройках, влияющих на конкретные фичи:

- фильтры/поиск — `forum/views.py` (`filter_backends`, `filterset_class`);
- пагинация — `REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]`;
- локализация — `LANGUAGE_CODE = "ru-ru"`, `TIME_ZONE = "Europe/Moscow"`,
  `USE_TZ = True` (все даты хранятся в UTC, отображаются в московском
  времени);
- статика — `STATIC_ROOT = BASE_DIR / "staticfiles"`.

См. также [pydoc: forum_project.settings](pydoc/forum_project.settings.html).

Дальше: [02. Модель данных](02-data-model.md).
