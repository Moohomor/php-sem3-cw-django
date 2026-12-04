"""Тесты экспорта тем форума в Excel (этап 7, пункты 8 и 14).

Проверяется ресурс ``TopicExportResource`` из ``forum.resources`` и два
сценария административного экспорта:

* экспорт всех тем и экспорт только закреплённых тем через действия
  административного сайта с выгрузкой XLSX-файла;
* доступность встроенной страницы экспорта django-import-export.

Отдельно проверяются объявленные русские заголовки, форматирование даты,
текстовые подписи статуса, закрепления и модерации, а также подстановка
названия категории вместо её числового идентификатора.
"""

import io

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from openpyxl import load_workbook

from forum.models import Category, Topic

User = get_user_model()


class TopicExportResourceTests(TestCase):
    """Проверки ресурса экспорта тем ``TopicExportResource``."""

    headers = [
        "ID",
        "Категория",
        "Заголовок темы",
        "Дата создания",
        "Статус",
        "Закреплена",
        "Модерация",
    ]

    date_pattern = r"^\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}$"

    def setUp(self):
        """Создаёт категории и темы с разными признаками."""
        self.category = Category.objects.create(name="Разработка")
        self.other_category = Category.objects.create(name="Тестирование")
        self.open_topic = Topic.objects.create(
            title="Первый вопрос",
            category=self.category,
            is_closed=False,
            pinned=True,
            moderated=True,
        )
        self.closed_topic = Topic.objects.create(
            title="Закрытая тема",
            category=self.other_category,
            is_closed=True,
            pinned=False,
            moderated=False,
        )
        self.plain_topic = Topic.objects.create(
            title="Обычная тема",
            category=self.category,
        )

    def _get_resource_class(self):
        """Возвращает класс ресурса или фиксирует его отсутствие."""
        from forum import resources as forum_resources

        resource_class = getattr(forum_resources, "TopicExportResource", None)
        if resource_class is None:
            self.fail("В модуле forum.resources нет класса TopicExportResource")
        return resource_class

    def _make_resource(self):
        """Создаёт экземпляр ресурса экспорта."""
        return self._get_resource_class()()

    def _dataset_rows(self, dataset):
        """Преобразует набор tablib в список словарей по заголовкам."""
        headers = [str(item) for item in dataset.headers]
        return [dict(zip(headers, row)) for row in dataset]

    def _workbook_rows(self, payload):
        """Загружает XLSX из байтов и возвращает строки листа."""
        workbook = load_workbook(io.BytesIO(payload), read_only=True)
        worksheet = workbook.active
        return list(worksheet.iter_rows(values_only=True))

    def _find_row(self, rows, topic):
        """Находит строку выгрузки по идентификатору темы."""
        headers = [str(item) for item in rows[0]]
        id_index = headers.index("ID")
        for row in rows[1:]:
            if str(row[id_index]) == str(topic.pk):
                return dict(zip(headers, row))
        self.fail(f"В выгрузке нет строки для темы с ID={topic.pk}")

    def test_resource_exists(self):
        """Класс ``TopicExportResource`` объявлен в модуле ресурсов."""
        resource_class = self._get_resource_class()
        self.assertTrue(isinstance(resource_class, type))

    def test_export_headers_are_russian_and_ordered(self):
        """Заголовки экспорта совпадают с семью русскими полями по порядку."""
        resource = self._make_resource()
        headers = [str(item) for item in resource.get_export_headers()]
        self.assertEqual(headers, self.headers)

    def test_export_all_topics_has_row_per_topic(self):
        """Выгрузка всех тем содержит по строке на каждую тему."""
        resource = self._make_resource()
        dataset = resource.export(Topic.objects.all())
        self.assertEqual(dataset.height, Topic.objects.count())

    def test_export_all_topics_formats_selected_row(self):
        """Строка темы содержит корректные значения всех колонок."""
        resource = self._make_resource()
        dataset = resource.export(Topic.objects.all())
        rows = self._dataset_rows(dataset)

        self.assertEqual(len(rows), Topic.objects.count())
        row = next(
            item
            for item in rows
            if str(item["ID"]) == str(self.closed_topic.pk)
        )

        self.assertEqual(str(row["ID"]), str(self.closed_topic.pk))
        self.assertEqual(row["Категория"], self.other_category.name)
        self.assertEqual(
            row["Заголовок темы"],
            self.closed_topic.title,
        )
        self.assertRegex(str(row["Дата создания"]), self.date_pattern)
        self.assertEqual(row["Статус"], "Закрыта")
        self.assertEqual(row["Закреплена"], "Нет")
        self.assertEqual(row["Модерация"], "Ожидает")

    def test_export_open_pinned_moderated_labels(self):
        """Открытая, закреплённая и прошедшая модерацию тема получает подписи."""
        resource = self._make_resource()
        dataset = resource.export(Topic.objects.all())
        rows = self._dataset_rows(dataset)
        row = next(
            item
            for item in rows
            if str(item["ID"]) == str(self.open_topic.pk)
        )

        self.assertEqual(row["Статус"], "Открыта")
        self.assertEqual(row["Закреплена"], "Да")
        self.assertEqual(row["Модерация"], "Прошла")

    def test_category_is_exported_as_name_not_numeric_id(self):
        """В колонке категории выводится название, а не числовой ID."""
        resource = self._make_resource()
        dataset = resource.export(Topic.objects.all())
        rows = self._dataset_rows(dataset)
        row = next(
            item
            for item in rows
            if str(item["ID"]) == str(self.plain_topic.pk)
        )

        self.assertEqual(row["Категория"], self.category.name)
        self.assertNotEqual(row["Категория"], str(self.category.pk))
        self.assertFalse(str(row["Категория"]).isdigit())

    def test_get_export_queryset_default_returns_all_topics(self):
        """Без параметра ``scope`` ресурс возвращает все темы по ID."""
        resource = self._make_resource()
        request = RequestFactory().get("/")
        queryset = resource.get_export_queryset(request)
        ids = [topic.pk for topic in queryset]
        self.assertEqual(
            ids,
            sorted(Topic.objects.values_list("id", flat=True)),
        )

    def test_get_export_queryset_scope_all_returns_all_topics(self):
        """Параметр ``scope=all`` возвращает все темы по ID."""
        resource = self._make_resource()
        request = RequestFactory().get("/?scope=all")
        queryset = resource.get_export_queryset(request)
        ids = [topic.pk for topic in queryset]
        self.assertEqual(
            ids,
            sorted(Topic.objects.values_list("id", flat=True)),
        )

    def test_get_export_queryset_scope_pinned_returns_pinned_only(self):
        """Параметр ``scope=pinned`` возвращает только закреплённые темы."""
        resource = self._make_resource()
        request = RequestFactory().get("/?scope=pinned")
        queryset = resource.get_export_queryset(request)
        ids = [topic.pk for topic in queryset]
        self.assertEqual(ids, [self.open_topic.pk])
        self.assertEqual(ids, sorted(ids))

    def test_dehydrate_methods_return_expected_values(self):
        """Методы dehydrate возвращают названия, дату и текстовые подписи."""
        resource = self._make_resource()
        topic = self.closed_topic

        self.assertEqual(
            resource.dehydrate_category_name(topic),
            self.other_category.name,
        )
        self.assertEqual(
            resource.dehydrate_created_at_human(topic),
            topic.created_at.strftime("%d.%m.%Y %H:%M"),
        )
        self.assertEqual(resource.dehydrate_status(topic), "Закрыта")
        self.assertEqual(resource.dehydrate_pinned_label(topic), "Нет")
        self.assertEqual(resource.dehydrate_moderated_label(topic), "Ожидает")

    def test_empty_export_has_only_header_row(self):
        """Пустая выгрузка содержит строку заголовков без данных."""
        resource = self._make_resource()
        dataset = resource.export(Topic.objects.none())
        self.assertEqual(dataset.height, 0)
        self.assertEqual([str(item) for item in dataset.headers], self.headers)

        rows = self._workbook_rows(dataset.export("xlsx"))
        self.assertEqual(len(rows), 1)
        self.assertEqual([str(item) for item in rows[0]], self.headers)


class AdminExportActionTests(TestCase):
    """Проверки административных действий экспорта тем в XLSX."""

    expected_headers = [
        "ID",
        "Категория",
        "Заголовок темы",
        "Дата создания",
        "Статус",
        "Закреплена",
        "Модерация",
    ]

    def setUp(self):
        """Создаёт администратора, категории и темы для выгрузки."""
        self.admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin12345",
        )
        self.client.force_login(self.admin_user)
        self.category = Category.objects.create(name="Экспорт")
        self.other_category = Category.objects.create(name="Архив")
        self.pinned_topic = Topic.objects.create(
            title="Закреплённая тема",
            category=self.category,
            pinned=True,
            is_closed=False,
            moderated=True,
        )
        self.regular_topic = Topic.objects.create(
            title="Обычная тема",
            category=self.other_category,
            pinned=False,
            is_closed=True,
            moderated=False,
        )

    def _workbook_rows(self, response):
        """Загружает XLSX из ответа административного действия."""
        workbook = load_workbook(
            io.BytesIO(response.content),
            read_only=True,
        )
        return list(workbook.active.iter_rows(values_only=True))

    def _post_action(self, action, topics):
        """Отправляет действие экспорта в список тем административного сайта."""
        selected = [str(topic.pk) for topic in topics]
        if not selected:
            selected = ["1"]
        return self.client.post(
            "/admin/forum/topic/",
            {
                "action": action,
                "_selected_action": selected,
                "select_across": "0",
                "index": "0",
            },
        )

    def _assert_xlsx_response(self, response):
        """Проверяет, что ответ является вложением XLSX."""
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response["Content-Type"])
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn(".xlsx", response["Content-Disposition"])

    def test_export_all_topics_action_returns_xlsx(self):
        """Действие ``export_all_topics_xlsx`` выгружает все темы."""
        response = self._post_action(
            "export_all_topics_xlsx",
            list(Topic.objects.all()),
        )
        self._assert_xlsx_response(response)

        rows = self._workbook_rows(response)
        self.assertEqual([str(item) for item in rows[0]], self.expected_headers)
        self.assertEqual(len(rows) - 1, Topic.objects.count())

    def test_export_pinned_topics_action_returns_only_pinned(self):
        """Действие ``export_pinned_topics_xlsx`` выгружает только закреплённые."""
        response = self._post_action(
            "export_pinned_topics_xlsx",
            list(Topic.objects.all()),
        )
        self._assert_xlsx_response(response)

        rows = self._workbook_rows(response)
        self.assertEqual(len(rows) - 1, Topic.objects.filter(pinned=True).count())

        headers = [str(item) for item in rows[0]]
        id_index = headers.index("ID")
        exported_ids = {
            str(row[id_index]) for row in rows[1:]
        }
        self.assertEqual(exported_ids, {str(self.pinned_topic.pk)})

    def test_export_action_with_empty_database_has_header_only(self):
        """При пустой базе выгрузка содержит только строку заголовков."""
        Topic.objects.all().delete()
        response = self._post_action("export_all_topics_xlsx", [])
        self._assert_xlsx_response(response)

        rows = self._workbook_rows(response)
        self.assertEqual(len(rows), 1)
        self.assertEqual([str(item) for item in rows[0]], self.expected_headers)

    def test_builtin_import_export_page_is_reachable(self):
        """Встроенная страница экспорта django-import-export доступна."""
        response = self.client.get("/admin/forum/topic/export/")
        self.assertEqual(response.status_code, 200)

    def test_exported_category_uses_category_name(self):
        """В XLSX-выгрузке категория представлена названием, а не ID."""
        response = self._post_action(
            "export_all_topics_xlsx",
            list(Topic.objects.all()),
        )
        self._assert_xlsx_response(response)

        rows = self._workbook_rows(response)
        headers = [str(item) for item in rows[0]]
        id_index = headers.index("ID")
        category_index = headers.index("Категория")

        exported = {
            str(row[id_index]): row[category_index] for row in rows[1:]
        }
        self.assertEqual(
            exported[str(self.pinned_topic.pk)],
            self.category.name,
        )
        self.assertNotEqual(
            exported[str(self.pinned_topic.pk)],
            str(self.category.pk),
        )
        self.assertFalse(str(exported[str(self.pinned_topic.pk)]).isdigit())
