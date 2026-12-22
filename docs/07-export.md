# 07. Экспорт тем в XLSX (django-import-export)

Задача: «сотрудник выгружает темы в Excel; выгрузка форматируется
по-русски, с названием категории вместо id; нужны две выгрузки — все темы
и только закреплённые». Реализовано библиотекой `django-import-export`
(`requirements.txt`: `django-import-export==4.4.6`, `openpyxl==3.1.5`).

## 1. Настройка библиотеки

1. `import_export` в `INSTALLED_APPS` (`forum_project/settings.py`).
2. Ресурс `TopicExportResource` в [`forum/resources.py`](../forum/resources.py).
3. `TopicAdmin` наследует `ExportMixin` и задаёт:
   - `resource_class = TopicExportResource`
   - `formats = [base_formats.XLSX]` (только XLSX).

`ExportMixin` добавляет на страницу списка тем кнопку **Export** и
встроенную страницу `/admin/forum/topic/export/`.

## 2. `TopicExportResource`: поля и колонки

```python
class TopicExportResource(resources.ModelResource):
    id = fields.Field(attribute="id", column_name="ID")
    category_name = fields.Field(attribute="category_name", column_name="Категория")
    title = fields.Field(attribute="title", column_name="Заголовок темы")
    created_at_human = fields.Field(attribute="created_at_human", column_name="Дата создания")
    status = fields.Field(attribute="status", column_name="Статус")
    pinned_label = fields.Field(attribute="pinned_label", column_name="Закреплена")
    moderated_label = fields.Field(attribute="moderated_label", column_name="Модерация")

    class Meta:
        model = Topic
        fields = ("id", "category_name", "title", "created_at_human",
                  "status", "pinned_label", "moderated_label")
        export_order = fields
```

Итоговые колонки (порядок задан `export_order`):

| № | Колонка | Атрибут | Откуда значение |
|---|---------|---------|-----------------|
| 1 | ID | `id` | `topic.id` |
| 2 | Категория | `category_name` | `dehydrate_category_name` → `topic.category.name` |
| 3 | Заголовок темы | `title` | `topic.title` |
| 4 | Дата создания | `created_at_human` | `dehydrate_created_at_human` → `%d.%m.%Y %H:%M` |
| 5 | Статус | `status` | `dehydrate_status` → `Открыта` / `Закрыта` |
| 6 | Закреплена | `pinned_label` | `dehydrate_pinned_label` → `Да` / `Нет` |
| 7 | Модерация | `moderated_label` | `dehydrate_moderated_label` → `Прошла` / `Ожидает` |

## 3. Кастомизация: методы ресурса

### 3.1 `get_export_queryset(request)` — область выгрузки

```python
def get_export_queryset(self, request):
    qs = Topic.objects.select_related("category").order_by("id")
    scope = getattr(request, "export_scope", None) if request else None
    if scope is None and request is not None:
        scope = request.GET.get("scope")
    if scope == "pinned":
        qs = qs.filter(pinned=True)
    return qs
```

Логика:

- базовый набор — все темы, `select_related("category")` (без N+1) и
  `order_by("id")` (стабильный порядок);
- `scope` берётся сначала из свойства `request.export_scope` (его
  выставляет действие админки), затем из `request.GET.get("scope")`;
- `scope == "pinned"` → только закреплённые.

Этот метод ресурса вызывают собственные действия админки
(`export_all_topics_xlsx` / `export_pinned_topics_xlsx` в
[`forum/admin.py`](../forum/admin.py)). Встроенная страница
`/admin/forum/topic/export/` идёт другим путём: библиотека сама вызывает
одноимённый метод уже у `TopicAdmin`, поэтому там `scope` обрабатывает
`TopicAdmin.get_export_queryset()`. Он временно убирает `scope` из
`request.GET` до вызова `ExportMixin` (иначе `ChangeList` принял бы его за
фильтр по полю `Topic.scope` и вернул 500), а затем при
`scope == "pinned"` добавляет `filter(pinned=True)` к queryset списка.
Поэтому `?scope=pinned` работает только на адресе `/export/`, а на списке
`/admin/forum/topic/?scope=pinned` Django ответит редиректом `?e=1`.

### 3.2 `dehydrate_category_name` — название вместо id

```python
def dehydrate_category_name(self, topic):
    return topic.category.name
```

`dehydrate_<field>` в django-import-export переопределяет значение колонки.
Без этого в «Категории» был бы числовой `category_id`.

### 3.3 `dehydrate_created_at_human` — читаемая дата

```python
def dehydrate_created_at_human(self, topic):
    return topic.created_at.strftime("%d.%m.%Y %H:%M")
```

Формат `ДД.ММ.ГГГГ ЧЧ:ММ`, например `10.01.2030 00:00`.

### 3.4 Текстовые подписи статуса/закрепления/модерации

```python
def dehydrate_status(self, topic):
    return "Закрыта" if topic.is_closed else "Открыта"

def dehydrate_pinned_label(self, topic):
    return "Да" if topic.pinned else "Нет"

def dehydrate_moderated_label(self, topic):
    return "Прошла" if topic.moderated else "Ожидает"
```

Булевы поля превращаются в понятные русские слова, а не `True/False`.

## 4. Два сценария сотрудника

### Сценарий A. «Выгрузить весь форум»

- **Цель:** получить полный список тем для отчёта.
- **Отбор строк:** все темы (12 на seed-базе).
- **Колонки:** все 7 (см. таблицу выше).
- **Кастомизация:** `scope` не задан → `get_export_queryset` возвращает
  всё; значения форматируются `dehydrate_*`.

### Сценарий B. «Выгрузить только закреплённые»

- **Цель:** отдельный файл с важными (закреплёнными) темами.
- **Отбор строк:** только `pinned=True` (4 на seed).
- **Колонки:** те же 7.
- **Кастомизация:** действие выставляет `request.export_scope = "pinned"`,
  `get_export_queryset` фильтрует по `pinned`.

## 5. Точные шаги в админке (скачать оба XLSX)

1. Войдите как `admin / admin12345`: `http://127.0.0.1:8000/admin/`.
2. Откройте **Темы** (`/admin/forum/topic/`).
3. **Сценарий A — все темы:**
   1. Поставьте галочку в заголовке таблицы (выбрать все).
   2. В выпадающем списке действий выберите
      **«Скачать XLSX: все темы»**.
   3. Нажмите **«Выполнить»** (Go).
   4. Скачается `forum_topics_all.xlsx`.
4. **Сценарий B — закреплённые темы:**
   1. Снова поставьте любую галочку (действие игнорирует выбранные строки).
   2. Выберите действие **«Скачать XLSX: закреплённые темы»**.
   3. Нажмите **«Выполнить»**.
   4. Скачается `forum_topics_pinned.xlsx`.

> Действия не зависят от того, какие строки отмечены: они выгружают весь
> форум / все закреплённые темы. Галочку всё равно нужно поставить, иначе
> Django не даст выполнить действие.

Дополнительно встроенная страница: `/admin/forum/topic/export/` — форма
экспорта `django-import-export` (можно выбрать формат XLSX и нажать
Export). Сценарий B через неё: `/admin/forum/topic/export/?scope=pinned`
— после отправки формы скачивается XLSX с 4 закреплёнными темами
(набор тот же, что у действия, но порядок строк по заголовку, как в
списке админки). Без `scope` та же страница выгружает все темы с учётом
фильтров списка.

### Что происходит в коде действия

```python
@admin.action(description="Скачать XLSX: все темы")
def export_all_topics_xlsx(self, request, _queryset):
    resource = self.resource_class()
    dataset = resource.export(queryset=resource.get_export_queryset(request))
    payload = dataset.export("xlsx")
    response = HttpResponse(payload, content_type=(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
    response["Content-Disposition"] = 'attachment; filename="forum_topics_all.xlsx"'
    return response
```

Действие для закреплённых отличается одной строкой:
`request.export_scope = "pinned"` и именем файла
`forum_topics_pinned.xlsx`.

## 6. Пустая выгрузка

Если тем нет, XLSX содержит **только строку заголовков** (7 колонок и 0
строк данных). Это проверяет
`test_empty_export_has_only_header_row` (`test_export.py`) и
`test_export_action_with_empty_database_has_header_only`. Заголовки при
этом всегда одни и те же:

```text
ID | Категория | Заголовок темы | Дата создания | Статус | Закреплена | Модерация
```

## 7. Готовые файлы примеров

В каталоге [`docs/examples/`](examples/README.md) лежат реальные выгрузки
с seed-базы, полученные тем же ресурсом:

| Файл | Строк | Область |
|------|:-----:|---------|
| [`topics_all.xlsx`](examples/topics_all.xlsx) | 12 | все темы |
| [`topics_pinned.xlsx`](examples/topics_pinned.xlsx) | 4 | только закреплённые |

Описание колонок и содержимое — в
[examples/README.md](examples/README.md). Пересобрать:

```bash
.venv/bin/python docs/generate_assets.py
```

## 8. Тесты экспорта

Файл [`forum/tests/test_export.py`](../forum/tests/test_export.py):

| Класс / тест | Что проверяет |
|--------------|---------------|
| `test_export_headers_are_russian_and_ordered` | 7 русских заголовков в нужном порядке |
| `test_export_all_topics_has_row_per_topic` | по строке на тему |
| `test_export_all_topics_formats_selected_row` | дата по шаблону, подписи «Закрыта/Нет/Ожидает» |
| `test_export_open_pinned_moderated_labels` | «Открыта/Да/Прошла» |
| `test_category_is_exported_as_name_not_numeric_id` | категория — название, не число |
| `test_get_export_queryset_scope_pinned_returns_pinned_only` | `scope=pinned` фильтрует |
| `test_empty_export_has_only_header_row` | пустая выгрузка = только заголовки |
| `AdminExportActionTests` | действия отдают XLSX (`Content-Type`, `attachment`), заголовки и число строк верны; `/admin/forum/topic/export/` доступна |

См. также [pydoc: forum.resources](pydoc/forum.resources.html).

Дальше: [08. Админка](08-admin.md).
