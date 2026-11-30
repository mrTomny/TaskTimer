"""Pure, read-only projection of TaskTimer tasks to Calendar V4 entries.

No Qt, database access, writes, timers or service instances in this module.
An active task appears at its current deadline; recorded completed cycles
appear at their recorded completion dates.  No dates are fabricated.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable
from tabs import time_service


CLOSED = frozenset({'Завершено', 'Успешно', 'Выполнено'})


@dataclass(frozen=True)
class CalendarEntry:
    id: str
    day: date
    time: str
    title: str
    client: str
    state: str  # planned, active, due, complete: matches approved Calendar widgets
    detail: str
    task_id: str
    archived: bool = False
    raw_status: str = ""


def _date_from_record(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        pass
    for fmt in ('%d.%m.%Y', '%d.%m.%Y %H:%M:%S'):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _deadline(task,tz_offset=None):
    deadline = getattr(task, 'deadline', None)
    if isinstance(deadline, datetime):
        if tz_offset is not None:deadline=time_service.normalize_datetime(deadline,tz_offset)
        return deadline.replace(tzinfo=None)
    if isinstance(deadline, date):
        return datetime(deadline.year, deadline.month, deadline.day)
    if isinstance(deadline, str):
        try:
            value=datetime.fromisoformat(deadline)
            if tz_offset is not None:value=time_service.normalize_datetime(value,tz_offset)
            return value.replace(tzinfo=None)
        except ValueError:
            return None
    return None


def project_calendar_tasks(active_tasks: Iterable, archived_tasks: Iterable, *, now=None, tz_offset=None):
    """Return stable, non-mutating entries. Ignore deleted tasks and invalid dates.

    Archive repository includes running tasks that have completed cycles.
    Dedupe by ID; the *current deadline* comes from the active repository.
    Completed cycles use completed_dates, not historical deadlines.
    """
    now = now or (time_service.now(tz_offset) if tz_offset is not None else datetime.now())
    if tz_offset is not None:now=time_service.normalize_datetime(now,tz_offset)
    if now.tzinfo is not None:
        now = now.replace(tzinfo=None)
    by_id = {}
    for task in archived_tasks:
        ident = str(getattr(task, 'id', '') or '')
        if ident and not getattr(task, 'deleted', False):
            by_id[ident] = task
    active_ids = set()
    for task in active_tasks:
        ident = str(getattr(task, 'id', '') or '')
        if ident and not getattr(task, 'deleted', False):
            by_id[ident] = task
            active_ids.add(ident)

    entries = []
    for ident, task in by_id.items():
        title = str(getattr(task, 'task', '') or 'Без названия')
        client = str(getattr(task, 'client', '') or 'Без клиента')
        status = str(getattr(task, 'status', '') or 'Ожидание')
        is_closed = status in CLOSED
        due = _deadline(task,tz_offset)

        if not is_closed and ident in active_ids and due is not None:
            state = 'due' if due < now else ('active' if status == 'В работе' else 'planned')
            entries.append(CalendarEntry(
                id=f'task:{ident}', day=due.date(), time=due.strftime('%H:%M'),
                title=title, client=client, state=state,
                detail=f'{status} · срок {due:%d.%m.%Y %H:%M}',
                task_id=ident, archived=False, raw_status=status,
            ))

        completion_dates = getattr(task, 'completed_dates', None) or []
        seen_dates = set()
        for raw in completion_dates:
            day = _date_from_record(raw)
            if day is None or day in seen_dates:
                continue
            seen_dates.add(day)
            entries.append(CalendarEntry(
                id=f'completed:{ident}:{day.isoformat()}', day=day, time='—',
                title=title, client=client, state='complete',
                detail='Зафиксировано выполнение этапа (время не указано)',
                task_id=ident, archived=True, raw_status=status,
            ))
        # Some old completed tasks have no completed_dates. Show their
        # recorded deadline, explicitly avoiding a false completion timestamp.
        if is_closed and not seen_dates and due is not None:
            entries.append(CalendarEntry(
                id=f'closed-deadline:{ident}', day=due.date(), time=due.strftime('%H:%M'),
                title=title, client=client, state='complete',
                detail='Завершённая задача · показан срок, фактическая дата закрытия неизвестна',
                task_id=ident, archived=True, raw_status=status,
            ))

    return sorted(entries, key=lambda e: (e.day, e.time == '—', e.time, e.id))
