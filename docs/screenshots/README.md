# Скриншоты живой проверки

Снимки сделаны в реальном браузере (Playwright Chromium) на запущенном
проекте с демонстрационными данными `seed_demo`. Они подтверждают
пользовательский путь: публичный каталог → вход в админку → форма темы →
история изменений → экспорт.

| Файл | Что видно | Что подтверждает |
|------|-----------|------------------|
| `01_api_topics_list.png` | browsable API `/api/topics/` без входа: пагинация, фильтры, 10 тем на странице | п. 1.2 — каталог открыт гостю, пагинация по 10 |
| `02_api_topic_detail.png` | карточка `/api/topics/1/` с полями `category_name`, `is_closed`, `pinned`, `created_at`, `moderated` | п. 1.2 — карточка объекта по id |
| `03_admin_login.png` | форма входа `/admin/login/` | п. 9 — сотрудник входит в админку |
| `04_admin_topic_list.png` | список тем: колонки ID, Заголовок, Категория, Закрыта, Закреплена, Модерируется, Дата создания, **Сообщений**; справа фильтры по категории/флагам; кнопка «Экспорт» | п. 9 — `list_display` + вычисляемая колонка, `list_filter`, экспорт |
| `05_admin_topic_form.png` | форма темы: группы «Основное», «Состояние», свёрнутое «Служебное», табличный inline «Сообщения» | п. 9 — `fieldsets`, `readonly_fields`, `PostInline` |
| `06_admin_history.png` | журнал темы: запись «Изменено» со старым → новым заголовком и вторая «Создано» | п. 7 — django-simple-history, старое и новое значения |
| `07_admin_export_page.png` | страница экспорта django-import-export | п. 8/14 — встроенная страница выгрузки |
| `08_api_login.png` | страница входа DRF `/api-auth/login/` | п. 1.3 — вход через SessionAuthentication |
| `09_api_search.png` | результат `/api/topics/?search=python` (5 тем) | п. 5 — SearchFilter по части заголовка |

## Как повторить

Из корня репозитория с активированным venv.

Linux / macOS:

```bash
rm -f db.sqlite3
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Windows (PowerShell):

```powershell
Remove-Item -Force db.sqlite3 -ErrorAction SilentlyContinue
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Откройте в браузере перечисленные адреса. Для скриншотов использован
чистый набор данных: 3 пользователя, 3 категории, 12 тем, 4 сообщения.
Единственное изменение — заголовок темы 1, сделанное через форму админки
специально для демонстрации истории (п. 7).
