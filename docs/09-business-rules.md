# 09. Бизнес-правила создания сообщений

При создании сообщения действуют три доменных правила. Они одинаково
работают для **двух маршрутов**:

- `POST /api/posts/` — тема передаётся в теле (`topic` + `body`);
- `POST /api/topics/{id}/create-posts/` — тема берётся из URL, в теле
  только `body`.

Правила:

1. Писать можно **только в открытую тему**.
2. Текст **после `strip()` не должен быть пустым**.
3. Длина текста **после `strip()` не больше 2000** символов.

## 1. Где что реализовано (два рубежа защиты)

```mermaid
flowchart TD
  A[POST /api/posts/ или<br/>POST /api/topics/id/create-posts/] --> B[PostSerializer.is_valid]
  B --> C{validate_topic<br/>тема закрыта?}
  C -->|да| E1[400 под ключом topic]
  C -->|нет| D{validate_body}
  D -->|пусто после strip| E2[400 под ключом body]
  D -->|> 2000| E3[400 под ключом body]
  D -->|ok, текст обрезан| F[save → INSERT]
  F --> G{DB CheckConstraint<br/>post_body_not_blank}
  G -->|body='' в обход API| H[IntegrityError]
  G -->|ok| I[201 Created]
```

| Правило | Где реализовано | Уровень |
|---------|-----------------|---------|
| Только открытая тема | `PostSerializer.validate_topic` | сериализатор (API) |
| Непустой текст после strip + сохранение обрезанного | `PostSerializer.validate_body` | сериализатор (API) |
| Лимит 2000 после strip | `PostSerializer.validate_body` | сериализатор (API) |
| Запрет пустой строки в БД | `Meta.constraints` → `CheckConstraint post_body_not_blank` | база данных |

`validate_topic`:

```python
def validate_topic(self, value):
    if value.is_closed:
        raise serializers.ValidationError("Тема закрыта: новые сообщения запрещены.")
    return value
```

`validate_body`:

```python
def validate_body(self, value):
    body = value.strip()
    if not body:
        raise serializers.ValidationError("Текст сообщения не может быть пустым.")
    if len(body) > 2000:
        raise serializers.ValidationError(
            "Текст сообщения не должен превышать 2000 символов.")
    return body
```

Особенность: поле объявлено как
`serializers.CharField(trim_whitespace=False, allow_blank=True)`, поэтому
DRF не отклоняет пробельный текст сам — это делает `validate_body`, чтобы
вернуть **доменное** сообщение и сохранить именно **обрезанный** текст.

## 2. Правило 1 — только открытая тема

| Запрос | Условие | Ожидаемо |
|--------|---------|----------|
| `POST /api/posts/` `{"topic": 1, "body": "..."}` | тема 1 открыта | `201 Created`, запись создана |
| `POST /api/posts/` `{"topic": 4, "body": "..."}` | тема 4 закрыта | `400`, ключ `topic` |
| `POST /api/topics/4/create-posts/` `{"body": "..."}` | тема 4 закрыта | `400`, ключ `topic` |

Точный ответ `400`:

```json
{ "topic": ["Тема закрыта: новые сообщения запрещены."] }
```

Закрытая тема при этом остаётся **читаемой** через
`GET /api/topics/4/` → `200` (закрытие запрещает писать, а не читать).

## 3. Правило 2 — текст не пустой после strip

| Вход `body` | Ожидаемо |
|-------------|----------|
| `""` | `400`, ключ `body` |
| `"   \n\t "` (только пробельные) | `400`, ключ `body` |
| поле отсутствует | `400`, ключ `body` |
| `"  текст  "` | `201`, сохраняется `"текст"` (обрезано) |

Точные сообщения:

```json
{ "body": ["Текст сообщения не может быть пустым."] }
```

```json
{ "body": ["Обязательное поле."] }
```

для отсутствующего поля в `/api/posts/`. (Через `create-posts` при
отсутствии `body` в теле в `data` попадает `None`, и DRF отвечает
`{"body": ["Это поле не может быть пустым."]}` — код `400` тот же.)

## 4. Правило 3 — не длиннее 2000 символов

Лимит применяется к тексту **после** `strip()`.

| Длина `body` | Ожидаемо |
|-------------|----------|
| 2000 | `201 Created`, сохраняется целиком (`len == 2000`) |
| 2001 | `400`, ключ `body`, запись не создаётся |

Точный ответ:

```json
{ "body": ["Текст сообщения не должен превышать 2000 символов."] }
```

## 5. База данных не меняется при ошибке

При любом `400` (закрытая тема, пусто, слишком длинно, нет темы, нет
`body`) **новых строк не появляется**, а уже существующие не изменяются и
не удаляются. Это явно проверяют:

- `test_closed_topic_attempt_preserves_existing_rows`
- `test_body_of_2001_chars_returns_400_without_row`
- `test_violation_preserves_existing_rows`
- `SharedRulesTests` — сравнение `Post.objects.count()` до и после на
  обоих маршрутах.

## 6. Оба маршрута ведут себя одинаково

Одна и та же валидация (один `PostSerializer`) гарантирует, что:

- валидный `body` принимается на обоих маршрутах (`201`);
- невалидный `body` отклоняется на обоих (`400`);
- текст обрезается одинаково (`"  общий текст  "` → `"общий текст"`).

Разница только в источнике темы:

| Маршрут | Тема | Пример |
|---------|------|--------|
| `/api/posts/` | поле `topic` в теле | `{"topic": 1, "body": "..."}` |
| `/api/topics/{id}/create-posts/` | `id` из URL (приоритет выше `topic` в теле) | `POST /api/topics/1/create-posts/` `{"body": "..."}` |

## 7. Проверочные тесты

Файл [`forum/tests/test_business_rules.py`](../forum/tests/test_business_rules.py):

| Класс | Правило | Примеры тестов |
|-------|---------|----------------|
| `RuleOneOpenTopicTests` | открытая тема | `test_post_in_closed_topic_returns_400_under_topic`, `test_closed_topic_attempt_preserves_existing_rows` |
| `RuleTwoNonBlankBodyTests` | непустой текст | `test_whitespace_only_body_returns_400_under_body`, `test_surrounding_spaces_are_trimmed_on_success`, `test_blank_body_has_domain_error_message` |
| `RuleThreeLengthTests` | лимит 2000 | `test_body_of_exactly_2000_chars_returns_201_and_is_stored`, `test_body_of_2001_chars_returns_400_without_row` |
| `SharedRulesTests` | оба маршрута | `test_whitespace_body_rejected_on_both_routes_without_rows`, `test_both_routes_trim_body_identically` |

`CheckConstraint` на уровне БД проверяется в
[`forum/tests/test_models.py`](../forum/tests/test_models.py):
`test_check_constraint_rejects_empty_body`.

См. также [pydoc: forum.serializers](pydoc/forum.serializers.html).

Дальше: [10. Тестирование](10-testing.md).
