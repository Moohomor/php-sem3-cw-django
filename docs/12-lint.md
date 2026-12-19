# 12. Статический анализ (pylint)

В качестве статического анализатора используется **pylint** с плагином
`pylint-django`. Проверка запускается из активированного виртуального
окружения и покрывает прикладной код обоих пакетов — `forum/` и
`forum_project/` — **включая тесты** в `forum/tests/`.

## 1. Команда и результат

Linux / macOS:

```bash
# активируем venv (из корня репозитория)
source .venv/bin/activate

# запуск проверки
pylint forum forum_project --fail-under=9
```

Windows (PowerShell):

```powershell
# активируем venv (из корня репозитория)
.venv\Scripts\Activate.ps1

# запуск проверки
pylint forum forum_project --fail-under=9
```

Эквивалентно без активации: `.venv/bin/pylint forum forum_project --fail-under=9`
(Linux/macOS) или `.venv\Scripts\pylint.exe forum forum_project --fail-under=9`
(Windows).

Финальная строка вывода:

```text
------------------------------------------------------------------
Your code has been rated at 9.95/10
```

Оценка **9.95/10** выше порога `9`, поэтому `--fail-under=9` не срабатывает и
процесс завершается с **кодом возврата 0**. Флаг `--fail-under` означает:
если оценка ниже указанной границы, pylint возвращает ненулевой статус — это
позволяет использовать команду в CI как автоматическую проверку.

### Что входит и что не входит в проверку

- Проверяются: все Python-модули `forum/` (модели, вьюсеты, сериализаторы,
  фильтры, админка, действия экспорта, команды управления, **тесты**) и
  `forum_project/` (настройки, `urls.py`, `asgi.py`, `wsgi.py`).
- Не проверяются сгенерированные и сервисные файлы:
  - `forum/migrations/` — сгенерированные Django миграции (`ignore = ["migrations", ...]`);
  - `manage.py` — сервисная точка входа (`ignore-paths = ["manage.py"]`);
  - `.venv/` — зависимости;
  - `staticfiles/` — собранная статическая раздача;
  - `docs/` — служебные скрипты генерации материалов документации.

Исключения заданы в конфигурации, а не «вручную» при запуске: обычная команда
из раздела 1 уже даёт указанный результат.

## 2. Конфигурация `pyproject.toml`

```toml
[tool.pylint.main]
load-plugins = ["pylint_django"]
django-settings-module = "forum_project.settings"
ignore = ["migrations", ".venv", "docs", "staticfiles"]
ignore-paths = ["manage.py"]
max-line-length = 100
max-attributes = 10
max-args = 7
max-positional-arguments = 7
```

Назначение параметров:

- `pylint_django` — учитывает специфику Django (модели, менеджеры, поля,
  декораторы), снижает число ложных срабатываний на фреймворковом коде;
- `django-settings-module` — плагину известны настройки проекта, что нужно
  для корректного анализа ORM-вызовов;
- `max-line-length = 100` — предел длины строки, принятый в проекте;
- `max-attributes = 10` — допустимое число атрибутов класса;
- `max-args = 7` и `max-positional-arguments = 7` — лимит аргументов
  функции/метода.

**Важно:** в конфигурации нет ни одного отключения целой категории — нет
`disable=...` ни в `[tool.pylint.main]`, ни в других секциях. Не отключаются
ни `R` (refactor), ни `C` (convention), ни `W` (warning). Все подавления носят
**локальный, точечный характер**: комментарий `# pylint: disable=...` стоит
на конкретной строке/в конкретном файле и снабжён объяснением в комментарии
или docstring.

## 3. Обоснование каждого точечного отключения

| Место | Сообщение | Почему отключено |
|-------|-----------|------------------|
| `forum/views.py:26`, `TopicViewSet(ReadOnlyModelViewSet)` | `too-many-ancestors` | `ReadOnlyModelViewSet` — это композиция миксинов DRF (`ListModelMixin`, `RetrieveModelMixin`, `GenericViewSet`, `GenericAPIView`, `ViewSetMixin`, `APIView` и др.). Число предков диктуется архитектурой DRF, а не сложностью нашего кода; сам класс несёт лишь несколько атрибутов конфигурации. |
| `forum/views.py:175`, `PostViewSet(ListModelMixin, CreateModelMixin, DestroyModelMixin, GenericViewSet)` | `too-many-ancestors` | Набор миксинов выбран явно и минимален для операций `list`/`create`/`destroy`; длинная цепочка наследования снова возникает внутри DRF. Переписывать вьюсет на `APIView` ради счётчика предков нецелесообразно. |
| `forum/views.py:149`, `create_posts(self, request, pk=None)` | `unused-argument` (`pk`) | Это объектное действие `@action(detail=True, url_path="create-posts")`: DRF передаёт `pk` из URL в сигнатуру. Аргумент намеренно не читается — тема извлекается через `self.get_object()`, что гарантирует приоритет темы из адреса над полем `topic` в теле запроса. Сигнатура обязательна для маршрута, поэтому `pk` нельзя убрать. |
| `forum/resources.py:25`, `class Meta` в `TopicExportResource` | `too-few-public-methods` | `Meta` — декларативный контейнер настроек `django-import-export` (`model`, `fields`, `export_order`, `name` и т. п.). По замыслу библиотеки он содержит только данные и не имеет публичных методов; «исправление» нарушило бы конфигурацию ресурса. |
| `forum/tests/test_history.py:18`, модуль целиком | `protected-access` | Тесты проверяют атрибуцию автора через `_history_user` — документированный хук `django-simple-history`. Это публичный API библиотеки для связки версии с пользователем, а не внутренний атрибут нашего кода; без обращения к нему невозможно проверить требование атрибуции. Отключение действует только на файл теста. |

В служебном скрипте `docs/generate_assets.py:64` есть ещё одно локальное
отключение `too-few-public-methods` у вспомогательного класса `_FakeRequest`:
он существует только для генерации заглушки запроса при рендере документации.
Файл находится в игнорируемом каталоге `docs/`, поэтому на оценку не влияет —
упомянут для полноты картины.

Каждое отключение сопровождается пояснением рядом с кодом: цель — не скрыть
проблему, а зафиксировать, что срабатывание анализатора вызвано фреймворком
или декларативной природой кода.

## 4. Оставшиеся сообщения `R0801` (duplicate-code)

В выводе остаются информационные сообщения `R0801: Similar lines in 2 files`.
Они **не подавлены конфигурацией**: категория `R` включена, `duplicate-code`
не отключён, сообщения видны в выводе и учитываются в оценке 9.95/10.

Типичные пары:

- `forum/tests/test_business_rules.py` ↔ `forum/tests/test_topic_actions.py` —
  одинаковые запросы к двум маршрутам (`/api/posts/` и
  `/api/topics/<pk>/create-posts/`) и зеркальные проверки, что бизнес-правила
  работают одинаково на обоих (см. [09](09-business-rules.md));
- `forum/tests/test_filter_ways.py` ↔ `forum/tests/test_personal_posts_api.py`
  и ↔ `forum/tests/test_topic_filters.py` — повторяющаяся подготовка
  fixtures/запросов и вызовы `_result_ids()` при проверке разных способов
  фильтрации;
- `forum/tests/test_q_queries.py` ↔ `forum/tests/test_topic_filters.py` —
  одинаковые помощники подготовки дат и получения множества идентификаторов;
- `forum/serializers.py` ↔ `forum/tests/test_catalog_api.py` /
  `forum/tests/test_topic_actions.py`, `forum/admin.py` ↔
  `forum/tests/test_admin_scenarios.py` — перечисление полей API и настроек
  админки повторяется в ожидаемых результатах тестов.

Это **осознанные зеркальные проверки**: тест обязан явно повторять ожидаемую
структуру ответа, набор ключей и значения, иначе проверка перестаёт быть
независимой от тестируемого кода. Вынос таких строк в общие помощники сделал
бы тесты менее читаемыми и ослабил бы контроль «одинакового поведения на двух
маршрутах». Поэтому дублирование оставлено как есть, а порог `--fail-under=9`
учитывает наличие этих сообщений: итоговая оценка всё равно 9.95/10.

Техническая деталь: pylint приписывает все `R0801` к искусственной строке
`forum_project/wsgi.py:1:0` — это особенность его отчёта по дублированию между
модулями, а не ошибка в `wsgi.py`.

## 5. Воспроизведение и ожидаемый результат

```bash
# из корня репозитория; Linux/macOS
source .venv/bin/activate
pylint forum forum_project --fail-under=9
echo $?
# ➜ 0
```

```powershell
# из корня репозитория; Windows (PowerShell)
.venv\Scripts\Activate.ps1
pylint forum forum_project --fail-under=9
$LASTEXITCODE
# ➜ 0
```

Ожидаемо:

- в конце вывода — `Your code has been rated at 9.95/10`;
- код возврата — `0` (проверка пройдена; порог 9 не нарушен);
- в выводе присутствуют `R0801`, но отсутствуют error-сообщения (`E`).

Назад: [11. Локальный запуск и Docker](11-local-and-docker.md).
