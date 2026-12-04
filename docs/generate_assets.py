"""Генератор артефактов документации курсовой работы.

Скрипт создаёт два вида артефактов, на которые ссылаются markdown-файлы в
каталоге ``docs``:

1. XLSX-выгрузки ``docs/examples/topics_all.xlsx`` и
   ``docs/examples/topics_pinned.xlsx`` — собираются из текущей (засеянной
   командой ``seed_demo``) базы через ``forum.resources.TopicExportResource``,
   то есть тем же кодом, что использует административное действие экспорта;
2. HTML-страницы ``docs/pydoc/*.html`` — генерируются стандартным модулем
   ``pydoc`` для перечисленных модулей проекта.

Запуск из корня проекта::

    .venv/bin/python docs/generate_assets.py

Скрипт не меняет поведение приложения: он только читает модели и пишет фай.
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
EXAMPLES_DIR = DOCS_DIR / "examples"
PYDOC_DIR = DOCS_DIR / "pydoc"

# Модули, для которых строится HTML-документация pydoc.
PYDOC_MODULES = [
    "forum",
    "forum.models",
    "forum.serializers",
    "forum.views",
    "forum.filters",
    "forum.resources",
    "forum.admin",
    "forum.queries",
    "forum_project.settings",
    "forum_project.urls",
]


def setup_django():
    """Настраивает Django до импорта модулей приложения."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "forum_project.settings")
    import django

    django.setup()


def generate_examples():
    """Выгружает темы в два XLSX-файла через ``TopicExportResource``."""
    from forum.resources import TopicExportResource

    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    resource = TopicExportResource()

    # «Все темы» — scope не задан (request=None).
    dataset_all = resource.export(queryset=resource.get_export_queryset(None))
    (EXAMPLES_DIR / "topics_all.xlsx").write_bytes(dataset_all.export("xlsx"))

    # «Только закреплённые» — эмулируем объект запроса с export_scope.
    class _FakeRequest:  # pylint: disable=too-few-public-methods
        """Минимальный заменитель HttpRequest для get_export_queryset."""

        export_scope = "pinned"
        GET = {}

    dataset_pinned = resource.export(
        queryset=resource.get_export_queryset(_FakeRequest())
    )
    (EXAMPLES_DIR / "topics_pinned.xlsx").write_bytes(
        dataset_pinned.export("xlsx")
    )

    print(
        "examples: all rows={}, pinned rows={}".format(
            dataset_all.height, dataset_pinned.height
        )
    )


def generate_pydoc():
    """Строит pydoc HTML в каталоге ``docs/pydoc``."""
    import pydoc

    PYDOC_DIR.mkdir(parents=True, exist_ok=True)
    original_cwd = os.getcwd()
    os.chdir(PYDOC_DIR)
    try:
        for module_name in PYDOC_MODULES:
            pydoc.writedoc(module_name)
            print(f"pydoc: {module_name}.html")
    finally:
        os.chdir(original_cwd)


def main():
    """Генерирует XLSX-примеры и pydoc HTML."""
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    setup_django()
    generate_examples()
    generate_pydoc()


if __name__ == "__main__":
    main()
