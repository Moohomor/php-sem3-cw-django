# Онлайн-форум — курсовая работа (вариант 18, оценка 5)

- **Тема:** онлайн-форум — REST API серверной части веб-приложения на Django и Django REST Framework.
- **Вариант:** 18 («Онлайн-форум»).
- **Желаемая оценка:** 5 (выполнены пункты 1–17 задания).
- **Репозиторий:** `https://github.com/Moohomor/php-sem3-cw-django`.

Этот файл — краткая инструкция для человека, который впервые видит проект: как запустить его локально или в Docker, как проверить ключевые требования и где искать подробности. Все числа, id и заголовки ниже относятся к **чистой базе**, созданной командой `seed_demo`. Если вы меняли данные вручную, сбросьте базу (см. [Сброс базы](#сброс-базы)) — иначе счётчики не совпадут.

Подробная пошаговая приёмка: [docs/13-acceptance-checklist.md](docs/13-acceptance-checklist.md). Полный отчёт: [docs/15-report.md](docs/15-report.md).

---

## 1. Версии и зависимости

| Компонент | Версия |
|-----------|--------|
| Python | 3.12 |
| Django | 5.2.8 |
| Django REST Framework (DRF) | 3.16.1 |
| django-filter | 26.2 |
| django-simple-history | 3.13.0 |
| django-import-export | 4.4.6 |
| openpyxl | 3.1.5 |
| whitenoise | 6.12.0 |
| gunicorn | 27.0.1 |
| pylint | 4.1.5 |
| pylint-django | 2.8.0 |

Все версии зафиксированы в [requirements.txt](requirements.txt). База данных — SQLite (по умолчанию `db.sqlite3`, путь переопределяется переменной `DJANGO_DB_PATH`).

---

## 2. Локальный запуск: быстрый старт

Рабочая директория — корень репозитория (каталог, где лежит `manage.py`). Путь в `cd` условный: подставьте свой. Команды выполняются в одном терминале по порядку.

### Linux / macOS

```bash
cd ~/php-sem3-cw-django

# 1. Чистая база и виртуальное окружение
rm -f db.sqlite3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Схема и демонстрационные данные
python manage.py migrate
python manage.py seed_demo

# 3. Сервер разработки (держим запущенным)
python manage.py runserver
```

### Windows (PowerShell)

```powershell
cd C:\Users\USER\Documents\php-sem3-cw-django

# 1. Чистая база и виртуальное окружение
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Схема и демонстрационные данные
python manage.py migrate
python manage.py seed_demo

# 3. Сервер разработки (держим запущенным)
python manage.py runserver
```

> **Windows:** если `python` не найден, используйте лаунчер `py -3.12` (и `py -3.12 -m venv .venv`). Если PowerShell запрещает активацию скрипта, разрешите её только для текущего окна: `Set-ExecutionPolicy -Scope Process Bypass`. В `cmd.exe` вместо `Activate.ps1` — `.venv\Scripts\activate.bat`, а удаление базы — `del /f /q db.sqlite3`.
>
> `gunicorn` из `requirements.txt` нужен только для Docker-образа (Linux) и на Windows локально не запускается; для разработки используется `runserver`.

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

### Демо-пользователи

| Логин | Пароль | Роль |
|-------|--------|------|
| `admin` | `admin12345` | суперпользователь, вход в `/admin/` |
| `anna` | `anna12345` | обычный пользователь, вход в API |
| `boris` | `boris12345` | обычный пользователь, вход в API |

Команда `seed_demo` **идемпотентна**: повторный запуск не дублирует категории, темы и сообщения, но переустанавливает пароли demo-учёток.

### Адреса после запуска

| Что | URL |
|-----|-----|
| Каталог тем | http://127.0.0.1:8000/api/topics/ |
| Карточка темы | http://127.0.0.1:8000/api/topics/1/ |
| Админка | http://127.0.0.1:8000/admin/ |
| Вход в browsable API | http://127.0.0.1:8000/api-auth/login/ |

### Сброс базы

Полный сброс (возвращает все id и счётчики к значениям из этого README).

Linux / macOS:

```bash
rm -f db.sqlite3
python manage.py migrate
python manage.py seed_demo
```

Windows (PowerShell):

```powershell
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python manage.py migrate
python manage.py seed_demo
```

Мягкий вариант (удаляет данные, оставляя файл базы) — одинаково на всех ОС:

```bash
python manage.py flush --no-input
python manage.py seed_demo
```

---

## 3. Таблица эндпоинтов

Базовый адрес: `http://127.0.0.1:8000`. Маршруты API регистрируются через `DefaultRouter` в [forum/urls.py](forum/urls.py) и подключаются с префиксом `api/`; аутентификация — сессия или Basic (`-u`).

| Метод | URL | Доступ | Статус и результат |
|-------|-----|--------|--------------------|
| `GET` | `/api/topics/` | гость (`AllowAny`) | `200`, список с пагинацией по 10: `count/next/previous/results`, `count: 12` |
| `GET` | `/api/topics/{id}/` | гость | `200` для существующей темы; `404` для неизвестного id (например, 999) |
| `GET` | `/api/topics/?category=2&pinned=true` | гость | `200`, фильтры складываются по «И»; нет совпадений — `200` с пустым `results` |
| `GET` | `/api/topics/?search=python` | гость | `200`, поиск по подстроке заголовка без учёта регистра (5 тем) |
| `GET` | `/api/topics/pinned/` | гость (`@action(detail=False)`) | `200`, закреплённые темы (id 1, 3, 7, 11); фильтры и поиск сохраняются |
| `GET` | `/api/topics/category/{id}/` | гость (`@action`) | `200` (для `category/2/` — 5 тем); нечисловой id в пути → `404` |
| `GET` | `/api/topics/by-query/?category=2&open=true` | гость (`@action`) | `200` (5 тем); нечисловой `category` → `400` |
| `POST`, `PUT`, `PATCH`, `DELETE` | `/api/topics/`, `/api/topics/{id}/` | гость и вошедший | `405 Method Not Allowed`: каталог доступен только на чтение |
| `GET` | `/api/posts/` | вошедший (`IsAuthenticated`) | `200`, только свои сообщения (у anna на чистой базе id 1 и 2) |
| `POST` | `/api/posts/` | вошедший | `201` при валидных данных; `400` при нарушении правил; без входа — `403` |
| `DELETE` | `/api/posts/{id}/` | вошедший | `204` для своего сообщения; `404` для чужого (объект скрыт фильтрацией по `owner`) |
| `POST` | `/api/topics/{id}/create-posts/` | вошедший (`get_permissions`) | `201`; без входа — `403`; закрытая тема — `400` под ключом `topic`; тема всегда берётся из URL |

Пять фильтров каталога: `category`, `pinned`, `since`, `moderated`, `is_closed`. Размер страницы — 10, параметр `page_size` отключён.

---

## 4. Два точных примера `curl`

Выполняйте их во втором терминале, пока в первом работает `runserver`. Проверять счётчик удобно командой:

```bash
python manage.py shell -c "from forum.models import Post; print(Post.objects.count())"
# ➜ 4 (на чистой базе до ваших созданий)
```

### Успешное создание: открытая тема 7

Тема 7 «Тестирование API» открыта (`is_closed=false`), поэтому запись создаётся; автор подставляется сервером из `request.user`, а не из тела запроса.

```bash
curl -i -u anna:anna12345 -H "Content-Type: application/json" \
  -d '{"topic": 7, "body": "Сообщение в тему 7"}' \
  http://127.0.0.1:8000/api/posts/
```

Ожидаемо: `201 Created`, в ответе `"topic": 7`, `"topic_title": "Тестирование API"`, `"owner": 2`, `"owner_username": "anna"`, `"body": "Сообщение в тему 7"`. Счётчик `Post.objects.count()` вырос на 1. Пробелы вокруг текста обрезаются (`strip()`).

### Отказ по правилу: закрытая тема 4

Тема 4 «Python и базы данных» закрыта (`is_closed=true`). Закрытие запрещает писать, но не запрещает читать карточку темы.

```bash
curl -i -u anna:anna12345 -H "Content-Type: application/json" \
  -d '{"topic": 4, "body": "Попытка в закрытую тему"}' \
  http://127.0.0.1:8000/api/posts/
```

Ожидаемо: `400 Bad Request` с телом `{"topic": ["Тема закрыта: новые сообщения запрещены."]}`. **Новая строка не создана**: `Post.objects.count()` остался прежним, старые записи не изменены. Это ошибка данных, а не прав доступа — не `403` и не `404`. Проверить, что чтение доступно: `curl http://127.0.0.1:8000/api/topics/4/` → `200`, `"is_closed": true`.

### Дополнительно: невалидный текст (необязательная проверка)

```bash
curl -i -u anna:anna12345 -H "Content-Type: application/json" \
  -d '{"topic": 1, "body": "   "}' \
  http://127.0.0.1:8000/api/posts/
# ➜ 400 {"body": ["Текст сообщения не может быть пустым."]}; строк в БД не прибавилось
```

Текст длиннее 2000 символов после `strip()` отвергается с сообщением «Текст сообщения не должен превышать 2000 символов.» под ключом `body`. Та же валидация действует и для `POST /api/topics/{id}/create-posts/` — там тема берётся из адреса, а поле `topic` в теле игнорируется.

---

## 5. Проверка и тестирование

```bash
python manage.py test forum
# ➜ Ran 191 tests in ... / OK

pylint forum forum_project --fail-under=9
# ➜ Your code has been rated at 9.95/10; код возврата 0

python manage.py check
# ➜ System check identified no issues (0 silenced).
```

- `test forum` создаёт отдельную тестовую БД, накатывает миграции и удаляет её после прогона — рабочий `db.sqlite3` не трогается, `runserver` не нужен.
- `pylint` проверяет каталоги `forum/` и `forum_project/`; сгенерированные миграции и `manage.py` исключены (`ignore = ["migrations", ".venv", "docs", "staticfiles"]`, `ignore-paths = ["manage.py"]` в `pyproject.toml`). Информационные сообщения `R0801` допустимы, сообщений уровня `E` нет. Запускайте pylint из активированного venv (или `.venv/bin/pylint ...` на Linux/macOS, `.venv\Scripts\pylint.exe ...` на Windows).
- `check` — быстрая проверка настроек проекта без запуска сервера.

---

## 6. Запуск в Docker

```bash
docker compose up --build                  # собрать образ и поднять сервис
docker compose up --build -d               # в фоне
docker compose logs -f web                 # логи
docker compose down                        # остановить (volume forum_data остаётся)
docker compose down -v                     # остановить и УДАЛИТЬ базу в volume
docker compose up --build                  # migrate + seed_demo выполнятся заново
```

Откройте http://127.0.0.1:8000/ — база **заполняется автоматически** при старте контейнера. Локальный `runserver` и Docker не должны работать одновременно на порту 8000.

**Детали образа и сервиса:**

- `Dockerfile`: база `python:3.12-slim`, `WORKDIR /app`, зависимости из `requirements.txt` (`pip install --no-cache-dir`), `collectstatic --noinput` на этапе сборки, `EXPOSE 8000`.
- Переменные окружения: `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=*`, `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1`; `DJANGO_DB_PATH=/app/data/db.sqlite3` задан в `docker-compose.yml`.
- Статика собирается при сборке и раздаётся WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`).
- Команда запуска: `python manage.py migrate --noinput && python manage.py seed_demo && gunicorn forum_project.wsgi:application --bind 0.0.0.0:8000 --workers 2`.
- Проброс порта `8000:8000`, том `forum_data` смонтирован в `/app/data`, `restart: unless-stopped`.

Если изменился код или статические файлы, нужна пересборка: `docker compose build --no-cache`, затем `docker compose up --build`.

---

## 7. Экспорт в Excel из админки

Войти: http://127.0.0.1:8000/admin/ → `admin / admin12345`, раздел **Темы** (`/admin/forum/topic/`).

1. Поставьте галочку у любой темы (без галочки Django не выполнит действие) → действие **«Скачать XLSX: все темы»** → **Выполнить**. Файл `forum_topics_all.xlsx`: 7 колонок и 12 строк данных.
2. Снова поставьте галочку → **«Скачать XLSX: закреплённые темы»** → **Выполнить**. Файл `forum_topics_pinned.xlsx`: те же 7 колонок и 4 строки (id 1, 3, 7, 11).

Выбранные строки **не влияют** на результат: действие выгружает весь форум или все закреплённые темы. Колонки: `ID | Категория | Заголовок темы | Дата создания | Статус | Закреплена | Модерация`. Дата в XLSX сдвинута на −3 ч относительно московской (`2030-01-10` → `09.01.2030 21:00`) — это хранение в UTC, не ошибка.

Готовые эталонные файлы: [docs/examples/topics_all.xlsx](docs/examples/topics_all.xlsx) (12 строк) и [docs/examples/topics_pinned.xlsx](docs/examples/topics_pinned.xlsx) (4 строки), описание — [docs/examples/README.md](docs/examples/README.md).

---

## 8. Карта документации

| Раздел | Содержание |
|--------|------------|
| [docs/README.md](docs/README.md) | оглавление документации |
| [01-architecture.md](docs/01-architecture.md) | архитектура MTV, слои проекта |
| [02-data-model.md](docs/02-data-model.md) | модели, связи, `on_delete`, демо-данные |
| [03-api.md](docs/03-api.md) | таблица эндпоинтов, сериализаторы, JSON-ответы |
| [04-filtering-and-q.md](docs/04-filtering-and-q.md) | пять фильтров, поиск, четыре способа фильтрации, `Q`-запросы |
| [05-actions.md](docs/05-actions.md) | действия `pinned` и `create_posts` |
| [06-history.md](docs/06-history.md) | история изменений `django-simple-history` |
| [07-export.md](docs/07-export.md) | выгрузка XLSX и два сценария модератора |
| [08-admin.md](docs/08-admin.md) | настройка админки под задачи сотрудника |
| [09-business-rules.md](docs/09-business-rules.md) | три бизнес-правила и неизменность БД при ошибке |
| [10-testing.md](docs/10-testing.md) | карта тестов (191 тест) |
| [11-local-and-docker.md](docs/11-local-and-docker.md) | локальный запуск, Docker, диагностика |
| [12-lint.md](docs/12-lint.md) | pylint, конфигурация, результат 9.95/10 |
| [13-acceptance-checklist.md](docs/13-acceptance-checklist.md) | пошаговая приёмка пунктов 1–17 |
| [14-defense-qa.md](docs/14-defense-qa.md) | ответы на вопросы защиты и контрольный вопрос |
| [15-report.md](docs/15-report.md) | полный отчёт по курсовой работе |
| [screenshots/README.md](docs/screenshots/README.md) | скриншоты живой проверки в браузере (API, админка, история, экспорт) |
| [docs/pydoc/index.html](docs/pydoc/index.html) | сгенерированная документация по коду (Pydoc) |

---

## 9. Проверка за 5 минут

Выполните по порядку на чистой базе после `seed_demo` (сервер запущен; `curl` — во втором терминале):

1. **Гость: список.** `curl -i http://127.0.0.1:8000/api/topics/` → `200`, `count: 12`, 10 тем на первой странице, `next` не `null`.
2. **Гость: карточка.** `curl http://127.0.0.1:8000/api/topics/1/` → `200`, `title: "Python для начинающих"`, `category_name: "Учёба"`, `pinned: true`.
3. **Вход.** Откройте http://127.0.0.1:8000/api-auth/login/ и войдите как `anna / anna12345` (для `curl` достаточно `-u anna:anna12345`); админка — отдельно `admin / admin12345` на http://127.0.0.1:8000/admin/.
4. **Создание сообщения.** Команда из [раздела 4](#успешное-создание-открытая-тема-7) с `topic: 7` → `201`, в базе появилась новая строка с `owner=anna`.
5. **Ошибка по правилу.** Команда с `topic: 4` из [раздела 4](#отказ-по-правилу-закрытая-тема-4) → `400` под ключом `topic`, число строк не выросло.
6. **Свой список.** `curl -u anna:anna12345 http://127.0.0.1:8000/api/posts/` → `200`, видны только сообщения anna (на чистой базе id 1, 2 плюс созданное вами).
7. **Чужое удаление.** `curl -i -u boris:boris12345 -X DELETE http://127.0.0.1:8000/api/posts/1/` → `404 Not Found`, сообщение anna осталось на месте.
8. **Фильтры и поиск.** `curl "http://127.0.0.1:8000/api/topics/?category=2&pinned=true"` → `count: 2`, id 3 и 7; `curl "http://127.0.0.1:8000/api/topics/?search=python"` → `count: 5`, id 1, 2, 4, 10, 11.
9. **Действия.** `curl http://127.0.0.1:8000/api/topics/pinned/` → `200`, 4 темы; `curl -u anna:anna12345 -H "Content-Type: application/json" -d '{"body": "Через действие"}' http://127.0.0.1:8000/api/topics/1/create-posts/` → `201`, `"topic": 1`, `"owner": 2`.
10. **Админка.** Войдите как `admin`, откройте `/admin/forum/topic/`: колонка «Сообщений» (у темы 1 — 2), поиск `Python` (5 тем), фильтры, три блока формы, inline «Сообщения».
11. **История.** В админке: тема 1 → изменить заголовок на `Python для новичков` → сохранить → `/admin/forum/topic/1/history/`: две версии, `Changed by = admin`, изменение `title: Python для начинающих → Python для новичков`.
12. **Экспорт.** Два действия из [раздела 7](#7-экспорт-в-excel-из-админки) → `forum_topics_all.xlsx` (12 строк) и `forum_topics_pinned.xlsx` (4 строки); сравните с `docs/examples/*.xlsx`.
13. **Тесты и линтер.** `python manage.py test forum` → `191 OK`; `pylint forum forum_project --fail-under=9` → `9.95/10`; `python manage.py check` → без замечаний.

---

## 10. Устранение неполадок

| Симптом | Причина и решение |
|---------|-------------------|
| `403 Forbidden` вместо `404` | Вы не вошли: добавьте `-u anna:anna12345` (`IsAuthenticated` → `403`, сообщение «Учетные данные не были предоставлены.»). |
| `404 Not Found` вместо `403` | Объект для вас «не существует»: чужое сообщение (`DELETE /api/posts/1/` от `boris`) или неизвестная тема (`GET /api/topics/999/`). Это намеренная защита от утечки чужих записей. |
| `405 Method Not Allowed` | Адрес есть, но метод запрещён: каталог тем read-only, POST/PUT/PATCH/DELETE недопустимы даже для вошедших. |
| `400 Bad Request` | Вы вошли, но нарушили бизнес-правило: закрытая тема, пустой текст или текст длиннее 2000 символов. Смотрите ключ `topic` или `body` в ответе. |
| Браузер требует CSRF, `curl` — нет | `curl -u` использует Basic-аутентификацию без сессионных cookie, поэтому CSRF-токен не нужен. В браузере через browsable API войдите через `/api-auth/login/` — DRF подставит токен автоматически; ручной POST из сессии без токена даёт `403 CSRF verification failed`. Не отключайте `CsrfViewMiddleware`. |
| `Error: That port is already in use.` | Порт 8000 занят: остановите другой процесс либо запустите `python manage.py runserver 8001`. Найти и остановить процесс: Linux/macOS — `lsof -i :8000`, затем `kill <PID>`; Windows (PowerShell) — `Get-NetTCPConnection -LocalPort 8000 \| Select-Object OwningProcess`, затем `Stop-Process -Id <PID>` (или `netstat -ano \| findstr :8000` и `taskkill /PID <PID> /F`). В Docker измените проброс на `"8001:8000"` в `docker-compose.yml` и выполните `docker compose up --build`. |
| Статика не отдаётся в Docker | Статика собирается на этапе сборки (`collectstatic`) и раздаётся WhiteNoise. Пересоберите образ: `docker compose build --no-cache` и `docker compose up --build`. Не запускайте контейнер с `DJANGO_DEBUG=0` без `DJANGO_ALLOWED_HOSTS`. |
| Пустой результат (`count: 0`) | Это не ошибка: `200` с пустым `results` — норма для несовпадшего фильтра или поиска. Поиск идёт только по заголовку (`?search=Практика` вернёт 0); `since` сравнивает дату включительно; пустое значение `?category=` фильтр не применяет. |
| Сбились id и счётчики | Сбросьте базу (см. [Сброс базы](#сброс-базы)): удалите `db.sqlite3` (`rm -f db.sqlite3` в Linux/macOS, `Remove-Item -Force db.sqlite3` в PowerShell), затем `python manage.py migrate` и `python manage.py seed_demo` (или `python manage.py flush --no-input` + `seed_demo`). В Docker: `docker compose down -v` удаляет volume `forum_data`, следующий `docker compose up --build` снова выполнит `migrate` и `seed_demo`. Команда `docker compose down` без `-v` базу сохраняет. |
| Кракозябры в консоли Windows | Терминал не в UTF-8: выполните `chcp 65001` и `$env:PYTHONUTF8=1` (PowerShell) или `set PYTHONUTF8=1` (cmd.exe); удобнее Windows Terminal. На данные в базе это не влияет. |
| pylint не проходит порог | Запускайте его из активированного venv и только на `forum forum_project`: сгенерированные миграции и `manage.py` исключены в `pyproject.toml`. Не «поднимайте» оценку массовым `disable=R,C,W`. |
