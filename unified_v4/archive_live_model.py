"""Read-only mapping of existing TaskTimer archive events to approved V4 rows.

No filesystem operations, databases, Qt, imports of TaskTimer runtime, or writes.
Date/time semantics intentionally match legacy tabs.archive.ArchiveTab.
"""
from __future__ import annotations
from datetime import datetime
import re
from visual_archive_v4.demo_data import ArchiveRecord

_CLOSED = frozenset({'Завершено', 'Успешно', 'Выполнено'})
_SPENT_RE = re.compile(r'Затрачено:\s*([\dчм\s]+)')
_HOURS = re.compile(r'(\d+)\s*ч')
_MINUTES = re.compile(r'(\d+)\s*м')
_DATE = re.compile(r'^\d{2}\.\d{2}\.\d{4}$')


def _minutes_from_text(text):
    hours = _HOURS.search(text)
    minutes = _MINUTES.search(text)
    return (int(hours.group(1)) if hours else 0) * 60 + (int(minutes.group(1)) if minutes else 0)


def records_from_tasks(tasks):
    """A record per completed event/date; exclude deleted and never mutate tasks."""
    result = []
    for task in tasks:
        if getattr(task, 'deleted', False):
            continue
        deadline = getattr(task, 'deadline', None)
        main_date = deadline.strftime('%d.%m.%Y') if isinstance(deadline, datetime) else ''
        completed = getattr(task, 'completed_dates', None) or []
        by_date = {}
        # Legacy archive also represents dates extracted from spent-time history.
        for event in (getattr(task, 'history', None) or []):
            match = _SPENT_RE.search(str(getattr(event, 'action', event)))
            if not match:
                continue
            event_time = getattr(event, 'timestamp', None)
            event_date = event_time.strftime('%d.%m.%Y') if isinstance(event_time, datetime) else main_date
            if event_date:
                by_date[event_date] = _minutes_from_text(match.group(1))
        dates = set(by_date)
        for text in completed:
            if isinstance(text, str) and _DATE.fullmatch(text):
                dates.add(text)
        if not completed and getattr(task, 'status', '') in _CLOSED and main_date:
            dates.add(main_date)
        seconds = max(0, int(getattr(task, 'time_spent', 0) or 0))
        for formatted in dates:
            try:
                day = datetime.strptime(formatted, '%d.%m.%Y').date()
            except ValueError:
                continue
            task_id = str(getattr(task, 'id', ''))
            if not task_id:
                continue
            result.append(ArchiveRecord(
                key=f'{task_id}:{formatted}', completed=day,
                client=str(getattr(task, 'client', '') or ''),
                task=str(getattr(task, 'task', '') or ''),
                minutes=by_date.get(formatted, seconds // 60),
            ))
    return sorted(result, key=lambda row: (row.completed, row.key), reverse=True)
