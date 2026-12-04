"""Запросы к темам форума с явной логикой Q-объектов.

Каждый запрос строится через операторы объединения ``|``, пересечения ``&``
и отрицания ``~``; скобки задают порядок вычисления условий. Например,
``pinned_or_recent_open_topics`` выбирает закреплённые или созданные с
указанной даты открытые темы нужной категории.
"""

from django.db.models import Q

from forum.models import Topic


def pinned_or_recent_open_topics(category_id, since_date):
    """Закреплённые или созданные с since_date темы категории, кроме закрытых."""
    return Topic.objects.filter(
        (Q(pinned=True) | Q(created_at__date__gte=since_date))
        & Q(category_id=category_id)
        & ~Q(is_closed=True)
    )


def pinned_or_open_moderated_topics(category_id):
    """Закреплённые или открытые прошедшие модерацию темы категории."""
    return Topic.objects.filter(
        (Q(pinned=True) | Q(is_closed=False))
        & Q(category_id=category_id)
        & ~Q(moderated=False)
    )
