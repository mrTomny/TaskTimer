"""Deterministic focus for floating V4: working -> nearest future -> overdue.

Shares original TaskTimer time semantics; no independent timer or writes.
"""
from datetime import datetime
from tabs.time_service import now, datetime_sort_timestamp, normalize_datetime

COMPLETED = frozenset(('Завершено', 'Успешно', 'Выполнено', 'Архив', 'В архиве'))


def select_focus_task(tasks, tz_offset=3, current=None):
    """One task for a read-only status view. Never selects an archived record.

    Future tasks use the original `deadline` (scheduled start), not an invented
    duration. Preserve repository order for ties and multiple working tasks.
    """
    candidates = [t for t in tasks if str(getattr(t, 'status', '')) not in COMPLETED]
    working = [t for t in candidates if str(getattr(t, 'status', '')) == 'В работе']
    if working:
        return working[0]
    today = current if current is not None else now(tz_offset)
    future = []
    overdue = []
    for index, task in enumerate(candidates):
        if str(getattr(task, 'status', '')) not in ('Ожидание', 'Время вышло'):
            continue
        date = normalize_datetime(getattr(task, 'deadline', None), tz_offset)
        if date is None:
            continue
        # Work with actual moments, not string comparisons of mixed timezone data.
        instant = datetime_sort_timestamp(date, tz_offset)
        group = future if date >= today else overdue
        group.append((instant, index, task))
    if future:
        return min(future, key=lambda row: (row[0], row[1]))[2]
    if overdue:
        # Most recent missed start has priority when no future task exists.
        return max(overdue, key=lambda row: (row[0], -row[1]))[2]
    paused = [t for t in candidates if str(getattr(t,'status','')) == 'Пауза']
    return paused[0] if paused else None
