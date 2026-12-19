# 11. локальный запуск и Docker

Два способа запустить проект: **локально** (venv + `runserver`) и в
**Docker** (gunicorn + volume для SQLite).

## 1. Требования

- Python **3.12** (см. `Dockerfile`: `FROM python:3.12-slim`).
- Зависимости — [`requirements.txt`](../requirements.txt):
  Django 5.2.8, DRF 3.16.1, django-filter 26.2, django-simple-history
  3.13.0, django-import-export 4.4.6, openpyxl 3.1.5, whitenoise 6.12.0,
  gunicorn 27.0.1, pylint + pylint-django.
- Docker + Docker Compose (для второго способа).

## 2. Локальный запуск

Все команды выполняются из корня репозитория (каталог, где лежит
`manage.py`). После активации venv команды `python`, `pip` и `pylint`
одинаковы на всех ОС.

### Linux / macOS

```bash
# 1. виртуальное окружение
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. схема БД и демо-данные
python manage.py migrate
python manage.py seed_demo

# 3. сервер разработки
python manage.py runserver
```

### Windows (PowerShell)

```powershell
# 1. виртуальное окружение
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt

# 2. схема БД и демо-данные
python manage.py migrate
python manage.py seed_demo

# 3. сервер разработки
python manage.py runserver
```

> В `cmd.exe` активация: `.venv\Scripts\activate.bat`. Если PowerShell
> запрещает запуск скрипта, разрешите его для текущего окна:
> `Set-ExecutionPolicy -Scope Process Bypass`. Без активации используйте
> `.venv/bin/python` (Linux/macOS) или `.venv\Scripts\python.exe` (Windows).
> `gunicorn` из `requirements.txt` предназначен только для Docker (Linux) и
> на Windows локально не запускается.

Открыть: `http://127.0.0.1:8000/`.

Другой порт (если 8000 занят) — одинаково после активации:

```bash
python manage.py runserver 8001
```

### Проверки качества

```bash
python manage.py test     # 191 тест
pylint forum forum_project manage.py  # оценка (см. 12-lint.md)
```

## 3. Запуск в Docker

```bash
# собрать образ и поднять сервис
docker compose up --build

# в фоне
docker compose up --build -d

# посмотреть логи
docker compose logs -f web

# остановить
docker compose down

# остановить и УДАЛИТЬ volume с базой (данные пропадут)
docker compose down -v
```

Что делает контейнер (`Dockerfile`, `CMD`):

```sh
python manage.py migrate --noinput && \
python manage.py seed_demo && \
gunicorn forum_project.wsgi:application --bind 0.0.0.0:8000 --workers 2
```

- `collectstatic` выполняется на этапе сборки образа
  (`RUN ... python manage.py collectstatic --noinput`);
- статику раздаёт WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`);
- база — SQLite в volume `forum_data`, смонтированном в `/app/data`;
- порт `8000` проброшен наружу (`ports: "8000:8000"`).

После `up` приложение доступно на `http://127.0.0.1:8000/`.

### Перезапуск и вход в контейнер

```bash
docker compose restart web          # перезапуск
docker compose exec web sh          # shell внутри контейнера
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py test
```

## 4. Переменные окружения

Читаются в `forum_project/settings.py` (см.
[01-architecture.md](01-architecture.md#61-переменные-окружения)). Префикс
`DJANGO_` имеет приоритет.

| Переменная | Локально | В Docker (`docker-compose.yml`) | Значение |
|------------|----------|-------------------------------|----------|
| `SECRET_KEY` | не задан (дemo-ключ) | не задан | секрет Django |
| `DJANGO_DEBUG` | `True` (по умолчанию) | `0` | режим отладки |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | `*` | разрешённые Host |
| `DJANGO_DB_PATH` | `BASE_DIR/db.sqlite3` | `/app/data/db.sqlite3` | путь к SQLite |

Пример локального запуска с переопределением.

Linux / macOS:

```bash
DJANGO_DEBUG=0 DJANGO_ALLOWED_HOSTS=example.com \
DJANGO_DB_PATH=/tmp/forum.sqlite3 \
python manage.py runserver
```

Windows (PowerShell):

```powershell
$env:DJANGO_DEBUG="0"; $env:DJANGO_ALLOWED_HOSTS="example.com"
$env:DJANGO_DB_PATH="$env:TEMP\forum.sqlite3"
python manage.py runserver
```

## 5. Демо-пользователи и данные

Создаются командой `seed_demo`:

| Логин | Пароль | Роль |
|-------|--------|------|
| `admin` | `admin12345` | суперпользователь (`is_superuser`, `is_staff`) |
| `anna` | `anna12345` | обычный пользователь |
| `boris` | `boris12345` | обычный пользователь |

Данные: 3 категории (`Учёба`, `Практика`, `Обсуждения`), 12 тем,
4 сообщения. Полная таблица тем — в
[02-data-model.md](02-data-model.md#9-демо-данные-seed_demo).

Команда идемпотентна: повторный запуск не дублирует строки и
переустанавливает пароли.

## 6. Чистая база с нуля

Сначала активируйте venv (см. раздел 2). Linux / macOS:

```bash
# Вариант 1: удалить файл и пересоздать
rm -f db.sqlite3
python manage.py migrate
python manage.py seed_demo

# Вариант 2: удалить только данные приложения (без удаления файла)
python manage.py flush --no-input
python manage.py seed_demo
```

Windows (PowerShell):

```powershell
# Вариант 1: удалить файл и пересоздать
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python manage.py migrate
python manage.py seed_demo

# Вариант 2: удалить только данные приложения (без удаления файла)
python manage.py flush --no-input
python manage.py seed_demo
```

> `flush` удаляет **все** данные, включая суперпользователя, и
> пересоздаёт их заново через `seed_demo`.

В Docker:

```bash
docker compose down -v      # удаляет volume forum_data
docker compose up --build   # migrate + seed_demo выполнятся заново
```

## 7. Диагностика проблем

### Порт 8000 занят

```text
Error: That port is already in use.
```

Решения. Просто занять другой порт (одинаково на всех ОС):

```bash
python manage.py runserver 8001
```

Или найти и остановить процесс, занявший порт.

Linux / macOS:

```bash
lsof -i :8000
kill <PID>
```

Windows (PowerShell):

```powershell
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
Stop-Process -Id <PID>
```

Для Docker — поменять проброс портов в `docker-compose.yml`
(`"8001:8000"`) и `docker compose up`.

### Статика не грузится (админка без CSS)

- Локально при `DEBUG=True` статику раздаёт сам `runserver`.
- Если `DEBUG=0` локально — выполните
  `python manage.py collectstatic --noinput` (после активации venv).
- В Docker статика уже собрана в образе (`/app/staticfiles`) и раздаётся
  WhiteNoise; если её нет, пересоберите образ:
  `docker compose build --no-cache`.

### 403 CSRF при POST в браузере / из curl

DRF использует `SessionAuthentication`, который требует CSRF-токен для
небезопасных методов при сессионной аутентификации. Решения:

- для `curl`/скриптов используйте **Basic**:
  `curl -u anna:anna12345 -X POST ...`;
- либо войдите через `/api-auth/login/` и работайте в browsable API
  (токен подставляется автоматически);
- не отключайте `CsrfViewMiddleware` в настройках — это небезопасно.

### Docker: нужно сбросить всё

```bash
docker compose down -v
docker compose build --no-cache
docker compose up
```

### `seed_demo` не нужен в продакшене

В `Dockerfile` `seed_demo` вызывается автоматически для учебной
демонстрации. Это учебный проект; в реальной эксплуатации демо-данные и
пароли нужно убрать из `CMD`.

## 8. URL для быстрой проверки

| Что | URL |
|-----|-----|
| Каталог тем | `http://127.0.0.1:8000/api/topics/` |
| Одна тема | `http://127.0.0.1:8000/api/topics/1/` |
| Закреплённые | `http://127.0.0.1:8000/api/topics/pinned/` |
| По категории (путь) | `http://127.0.0.1:8000/api/topics/category/1/` |
| Ручная фильтрация | `http://127.0.0.1:8000/api/topics/by-query/?category=1&open=true` |
| Поиск | `http://127.0.0.1:8000/api/topics/?search=python` |
| Личные сообщения | `http://127.0.0.1:8000/api/posts/` (нужен вход) |
| Вход browsable API | `http://127.0.0.1:8000/api-auth/login/` |
| Админка | `http://127.0.0.1:8000/admin/` |
| Список тем в админке | `http://127.0.0.1:8000/admin/forum/topic/` |
| Страница экспорта | `http://127.0.0.1:8000/admin/forum/topic/export/` |
| История темы | `http://127.0.0.1:8000/admin/forum/topic/1/history/` |

Дальше: [12. Линтер](12-lint.md).
