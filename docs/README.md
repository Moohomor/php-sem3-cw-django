# Документация курсовой работы: онлайн-форум на Django

Учебный проект — REST API форума (вариант 18). Это подробное руководство
для новичка: оно объясняет, **как устроен проект**, **где что лежит** и
**как проверить требования** вручную и тестами.

## Порядок чтения (от простого к сложному)

Документы пронумерованы так, чтобы каждый следующий опирался на
предыдущие. Читайте по порядку.

| № | Документ | О чём |
|---|----------|-------|
| 01 | [Архитектура](01-architecture.md) | MTV/MVC, структура проекта, путь запроса, модули, настройки |
| 02 | [Модель данных](02-data-model.md) | ER-диаграмма, поля, связи, `on_delete`, `Meta`, seed-данные |
| 03 | [REST API](03-api.md) | Все эндпоинты, сериализаторы, примеры JSON, коды ответов |
| 04 | [Фильтрация и Q-запросы](04-filtering-and-q.md) | 5 фильтров, поиск, 4 способа фильтрации, два `Q`-запроса |
| 05 | [Действия ViewSet](05-actions.md) | `@action pinned` и `create-posts`, общая валидация |
| 06 | [История изменений](06-history.md) | `django-simple-history`, админка, ORM `Topic.history` |
| 07 | [Экспорт в XLSX](07-export.md) | `django-import-export`, ресурс, два сценария выгрузки |
| 08 | [Админка](08-admin.md) | 5 сценариев сотрудника, настройки `TopicAdmin` |
| 09 | [Бизнес-правила](09-business-rules.md) | Открытая тема, непустой текст, лимит 2000 |
| 10 | [Тестирование](10-testing.md) | TDD, команда тестов, карта тестов, 191 тест |
| 11 | [Локальный запуск и Docker](11-local-and-docker.md) | Команды, переменные окружения, отладка |
| 12 | [Линтер](12-lint.md) | `pylint`, оценка 9.95/10, конфиг и `disable` |
| 13 | [Пошаговая приёмка](13-acceptance-checklist.md) | Чек-лист пунктов 1.1–17: команды, ожидаемый результат, типичные ошибки |
| 14 | [Вопросы защиты](14-defense-qa.md) | 30 вопросов по Django и DRF + контрольный вопрос 18-го варианта |
| 15 | [Отчёт по заданию](15-report.md) | Полный отчёт: предметная область, пункты 1–17, результаты и выводы |

Дополнительные артефакты:

- [Скриншоты живой проверки](screenshots/README.md) — каталог API,
  админка, форма темы, история изменений, экспорт и вход DRF.

- [Примеры XLSX](examples/README.md) — реальные выгрузки тем
  (`topics_all.xlsx`, `topics_pinned.xlsx`) и описание колонок.
- [pydoc HTML](pydoc/index.html) — авто-документация по модулям.

## Карта проекта (что где лежит)

```text
php-sem3-cw-django/
├── manage.py                     # точка входа Django
├── requirements.txt              # зависимости (Django 5.2, DRF, …)
├── pyproject.toml                # конфиг pylint
├── Dockerfile                    # образ приложения (gunicorn)
├── docker-compose.yml            # сервис web + volume для SQLite
├── db.sqlite3                    # локальная база (после seed_demo)
├── forum_project/               # «проект» (настройки и корневые маршруты)
│   ├── settings.py               # настройки (env-переменные, DRF, БД)
│   ├── urls.py                   # admin/ , api/ , api-auth/
│   ├── wsgi.py / asgi.py         # точки входа WSGI/ASGI
├── forum/                        # «приложение» (домен форума)
│   ├── models.py                 # Category, Topic, Post (+ HistoricalTopic)
│   ├── serializers.py            # TopicSerializer, PostSerializer
│   ├── views.py                  # TopicViewSet, PostViewSet
│   ├── filters.py                # TopicFilter (5 фильтров)
│   ├── queries.py                # два Q-запроса
│   ├── resources.py              # TopicExportResource (XLSX)
│   ├── admin.py                  # админка: TopicAdmin, inline, экспорт
│   ├── pagination.py             # пагинация по 10
│   ├── urls.py                   # DefaultRouter: topics, posts
│   ├── apps.py                   # ForumConfig
│   ├── migrations/               # 0001_initial, 0002_historicaltopic
│   ├── management/commands/
│   │   └── seed_demo.py          # демо-данные
│   └── tests/                    # 16 файлов, 191 тест
└── docs/                         # эта документация
    ├── generate_assets.py        # генератор XLSX и pydoc
    ├── examples/                 # готовые XLSX
    └── pydoc/                    # HTML-документация модулей
```

## Быстрый старт

Из корня репозитория (там, где `manage.py`). Подробнее — [11-local-and-docker.md](11-local-and-docker.md).

Linux / macOS:

```bash
# 1. зависимости (если .venv ещё нет)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. миграции и демо-данные
python manage.py migrate
python manage.py seed_demo

# 3. запуск
python manage.py runserver
# открыть http://127.0.0.1:8000/api/topics/  и  /admin/

# 4. все тесты
python manage.py test
```

Windows (PowerShell):

```powershell
# 1. зависимости (если .venv ещё нет)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. миграции и демо-данные
python manage.py migrate
python manage.py seed_demo

# 3. запуск
python manage.py runserver
# открыть http://127.0.0.1:8000/api/topics/  и  /admin/

# 4. все тесты
python manage.py test
```

> В остальных документах команды вида `.venv/bin/python ...` записаны для
> Linux/macOS. В Windows используйте `.venv\Scripts\python.exe ...` или
> активируйте venv и пишите `python ...`.

Демо-пользователи: `admin / admin12345` (суперпользователь), `anna /
anna12345`, `boris / boris12345`.

## Куда смотреть в первую очередь

- Хотите понять данные? → [02-data-model.md](02-data-model.md).
- Хотите дёргать API через `curl`? → [03-api.md](03-api.md).
- Проверяете требования «фильтры / Q / экспорт / история»? →
  [04](04-filtering-and-q.md), [06](06-history.md), [07](07-export.md).
- Сдаёте тесты/линтер? → [10](10-testing.md), [12](12-lint.md).
- Принимаете работу по пунктам 1.1–17? → [13](13-acceptance-checklist.md).
- Готовитесь к защите? → [14](14-defense-qa.md).
- Нужен готовый отчёт по заданию? → [15](15-report.md).
