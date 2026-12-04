# 08. Админка: сценарии сотрудника

Админка настроена в [`forum/admin.py`](../forum/admin.py). Здесь пять
типовых сценариев сотрудника форума — «модератора», которому нужно
просматривать и править темы. Для каждого: какой настройкой `TopicAdmin`
он закрыт и какие шаги сделать в интерфейсе.

## 0. Доступ

- Демо-суперпользователь: **`admin / admin12345`** (создаётся
  `seed_demo`, `is_superuser=True`, `is_staff=True`).
- Вход: `http://127.0.0.1:8000/admin/`.
- Обычные пользователи `anna / anna12345`, `boris / boris12345` — не
  персонал, в админку не входят (используются для API и демонстрации прав).

Регистрация моделей:

| Модель | Класс админки | `list_display` |
|--------|---------------|----------------|
| `Category` | `CategoryAdmin` | `id`, `name` |
| `Topic` | `TopicAdmin` | `id`, `title`, `category`, `is_closed`, `pinned`, `moderated`, `created_at`, `posts_count` |
| `Post` | `PostAdmin` | `id`, `topic`, `owner`, `body` |

## 1. Сценарий «Сколько сообщений в теме» (вычисляемая колонка)

- **Настройка:** метод `posts_count` + `@admin.display(description="Сообщений",
  ordering="posts_total")`; агрегат в `get_queryset`:

  ```python
  def get_queryset(self, request):
      return super().get_queryset(request).select_related("category").annotate(
          posts_total=Count("posts"))

  @admin.display(description="Сообщений", ordering="posts_total")
  def posts_count(self, obj):
      return getattr(obj, "posts_total", obj.posts.count())
  ```

- **Зачем:** `annotate` считает число сообщений одним SQL-запросом; колонка
  сортируется по клику (ordering=`posts_total`).
- **Шаги:**
  1. Войти как `admin`.
  2. **Темы** → в таблице справа колонка **«Сообщений»**.
  3. Нажать на её заголовок — список отсортируется по числу сообщений.
- У темы «Python для начинающих» в демо 2 сообщения, у «Тестирование API»
  — 1, у остальных 0.

## 2. Сценарий «Найти тему по слову»

- **Настройка:** `search_fields = ("title", "category__name")`.
- **Шаги:**
  1. **Темы** → поле поиска сверху.
  2. Ввести `Python` → показывает темы, где «Python» в заголовке.
  3. Ввести `Практика` → показывает темы категории «Практика»
     (поиск по `category__name`).
  4. **Искать** (Enter).

## 3. Сценарий «Отфильтровать по категории и флагам»

- **Настройка:** `list_filter = ("category", "is_closed", "pinned", "moderated")`.
- **Шаги:**
  1. **Темы** → правая панель **Фильтр**.
  2. По категории: раскрыть **Категория** → выбрать «Практика».
  3. По состоянию: раскрыть **Закрыта** → «Да» (только закрытые).
  4. Фильтры комбинируются (пересечение).
- В URL видны параметры вида
  `?category__id__exact=2&is_closed__exact=1`.

## 4. Сценарий «Аккуратное редактирование темы» (fieldsets + readonly)

- **Настройка:** `fieldsets` и `readonly_fields`:

  ```python
  fieldsets = (
      ("Основное", {"fields": ("title", "category")}),
      ("Состояние", {"fields": ("is_closed", "pinned", "moderated")}),
      ("Служебное", {"fields": ("created_at",), "classes": ("collapse",)}),
  )
  readonly_fields = ("created_at",)
  ```

- **Шаги:**
  1. **Темы** → открыть тему (клик по заголовку) → **Изменить**.
  2. Поля сгруппированы в блоки **«Основное»**, **«Состояние»**,
     **«Служебное»** (последний свёрнут — раскрывается кликом).
  3. `created_at` показан, но **серый** — его нельзя изменить.
  4. Меняем, например, **Закреплена** → **Сохранить**.
- Группировка помогает не перепутать «содержание» и «состояние».

## 5. Сценарий «Править сообщения прямо на странице темы» (inline)

- **Настройка:** `PostInline(admin.TabularInline)` и
  `inlines = [PostInline]`:

  ```python
  class PostInline(admin.TabularInline):
      model = Post
      extra = 0
      fields = ("owner", "body")
  ```

- **Шаги:**
  1. Открыть тему → **Изменить**.
  2. Внизу блок **«Сообщения»** — таблица сообщений этой темы.
  3. Править текст/автора, удалять (галочка Delete), добавлять новые строки.
  4. **Сохранить** — изменения inline сохраняются вместе с темой.
- `extra = 0` — пустые строки не показываются, пока не нажата «Добавить».

## 6. Дополнительные возможности на той же странице

Настроены в том же `TopicAdmin`:

- **Экспорт XLSX** (см. [07-export.md](07-export.md)):
  - действия **«Скачать XLSX: все темы»** и
    **«Скачать XLSX: закреплённые темы»**;
  - встроенная страница `/admin/forum/topic/export/`;
  - `formats = [base_formats.XLSX]`.
- **История изменений** (см. [06-history.md](06-history.md)):
  - наследование от `SimpleHistoryAdmin`;
  - кнопка **История** → `/admin/forum/topic/<id>/history/`;
  - колонка **Changes** показывает diff `старое → новое`.
- **Отдельные модели:** `CategoryAdmin` (список категорий) и
  `PostAdmin` (все сообщения с колонками topic/owner/body).

## 7. Сопоставление сценариев и настроек (сводка)

| Сценарий | Настройка `TopicAdmin` | Где в UI |
|----------|------------------------|----------|
| Число сообщений | `posts_count`, `get_queryset` (annotate) | колонка «Сообщений» |
| Поиск | `search_fields` | поле поиска |
| Фильтры | `list_filter` | панель «Фильтр» |
| Редактирование | `fieldsets`, `readonly_fields` | блоки на странице темы |
| Сообщения в теме | `PostInline`, `inlines` | блок «Сообщения» |
| Экспорт | `ExportMixin`, `resource_class`, `actions` | меню действий / Export |
| История | `SimpleHistoryAdmin` | кнопка «История» |

## 8. Тесты админки

- [`forum/tests/test_admin_registration.py`](../forum/tests/test_admin_registration.py):
  модели зарегистрированы, у каждой есть `list_display`.
- [`forum/tests/test_admin_scenarios.py`](../forum/tests/test_admin_scenarios.py):
  `TopicAdminConfigTests` проверяет `list_display`, `posts_count`,
  `search_fields`, `list_filter`, `fieldsets`, `readonly_fields`,
  `PostInline`; `AdminPageTests` запрашивает реальные страницы
  (`/admin/forum/topic/`, `?q=...`, фильтры, change-страницу, history).
- [`forum/tests/test_history.py`](../forum/tests/test_history.py) и
  [`forum/tests/test_export.py`](../forum/tests/test_export.py) — история и
  экспорт.

См. также [pydoc: forum.admin](pydoc/forum.admin.html).

Дальше: [09. Бизнес-правила](09-business-rules.md).
