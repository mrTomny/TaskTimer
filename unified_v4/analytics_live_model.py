"""Read-only, auditable TaskTimer analytics projection.

Do not invent created dates or reconstruct work-session dates from cumulative
``time_spent``. Historical minutes belong to the date of their *journal event*
(not necessarily the date each minute was actually worked). The running part
of the current session is split across calendar days. All values are TEST-only
at the access-layer boundary; this model itself performs no I/O.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import re
from typing import Iterable

from visual_analytics_v4.demo_data import DayRecord
from tabs.time_service import get_timezone, normalize_tz_offset

PERIODS = (7, 30, 90)
DONE = frozenset(('Завершено', 'Успешно', 'Выполнено'))
_SPENT_MARKER = re.compile(r'Затрачено:\s*([^\]\r\n]{1,45})', re.IGNORECASE)
_HOURS = re.compile(r'(\d+)\s*ч', re.IGNORECASE)
_MINUTES = re.compile(r'(\d+)\s*м', re.IGNORECASE)


@dataclass(frozen=True)
class AnalyticsSnapshot:
    period: int
    daily: tuple[DayRecord, ...]
    total_minutes: int
    completed: int
    closed: int
    sessions: int
    active_days: int
    average_minutes: int
    peak_day: date | None
    peak_minutes: int
    distribution: dict[str, int]
    clients: tuple[tuple[str, int], ...]
    undated_seconds: int
    distinct_tasks: int


def _safe_seconds(value) -> int:
    try:
        return max(0, int(value or 0))
    except (ValueError, TypeError, OverflowError):
        return 0


def _spent_seconds(text: str) -> int:
    """Only parse explicitly logged durations; do not infer from deadlines."""
    marker = _SPENT_MARKER.search(str(text or ''))
    if not marker:
        return 0
    value = marker.group(1)
    hours = _HOURS.search(value)
    minutes = _MINUTES.search(value)
    if not hours and not minutes:
        return 0
    return ((int(hours.group(1)) if hours else 0) * 3600 +
            (int(minutes.group(1)) if minutes else 0) * 60)


def _as_report_time(value, app_tz, local_tz):
    if not isinstance(value, datetime):
        return None
    # HistoryEvent timestamps in the current SQLite schema are naive local-PC
    # timestamps; setting the application offset must not reinterpret the clock.
    if value.tzinfo is None and local_tz is not None:
        value = value.replace(tzinfo=local_tz)
    # Without an explicit fixture timezone, Python uses the historical local
    # UTC offset for this timestamp (including Windows DST transitions).
    return value.astimezone(app_tz)


def _current_session_start(value, local_tz):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=local_tz) if local_tz is not None else value.astimezone()
        return value
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip())
    except (ValueError, TypeError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=local_tz) if local_tz is not None else parsed.astimezone()
    return parsed


def _task_identity(task):
    task_id = getattr(task, 'id', None)
    return str(task_id) if task_id is not None and str(task_id).strip() else None


def _distinct_tasks(active_tasks: Iterable, archived_tasks: Iterable):
    """Archive includes active tasks with completed_dates: dedupe by ID."""
    result = []
    seen = set()
    for task in (*tuple(active_tasks), *tuple(archived_tasks)):
        if getattr(task, 'deleted', False):
            continue
        task_id = _task_identity(task)
        if task_id is not None:
            if task_id in seen:
                continue
            seen.add(task_id)
        result.append(task)
    return result


def project_analytics(active_tasks, archived_tasks, *, period=30,
                      now: datetime | None = None, tz_offset=3,
                      local_tz=None) -> AnalyticsSnapshot:
    """Return period-correct metrics from Task and HistoryEvent data.

    - 'Completed' means a recorded successful monthly stage, plus a recorded
      final completion. Cancelled/closed tasks are not successful stages.
    - 'Closed' counts final archive events, including cancellations.
    - Time per day is attributed by journal timestamp. Cumulative saved
      ``time_spent`` has NO daily timestamp and is reported separately.
    - A running session is split at app-timezone midnight, without adding the
      saved base again. Finished work is never automatically put on 'today'.
    - Sessions count actual recorded 'Взято в работу' events, not guessed days.
    - The balance is a current snapshot of ALL unique tasks, not period-filtered.
    """
    if period not in PERIODS:
        raise ValueError('Supported periods: 7, 30, 90 days')
    tz = get_timezone(normalize_tz_offset(tz_offset))
    if now is None:
        now = datetime.now(tz)
    elif now.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    now = now.astimezone(tz)
    end = now.date()
    start = end - timedelta(days=period - 1)
    date_secs = defaultdict(int)
    date_completed = defaultdict(int)
    date_sessions = defaultdict(int)
    client_date_seconds = defaultdict(int)
    closed = 0
    undated_seconds = 0
    counts = {'done': 0, 'active': 0, 'waiting': 0, 'overdue': 0}
    tasks = _distinct_tasks(active_tasks, archived_tasks)

    for task in tasks:
        status = str(getattr(task, 'status', '') or '')
        if status in DONE:
            counts['done'] += 1
        elif status == 'В работе':
            counts['active'] += 1
        else:
            deadline = _as_report_time(getattr(task, 'deadline', None), tz, tz)  # saved app-local date
            if status == 'Время вышло' or (deadline is not None and deadline < now):
                counts['overdue'] += 1
            else:
                counts['waiting'] += 1

        client = str(getattr(task, 'client', '') or '').strip() or 'Без клиента'
        # These stored seconds can include completed tasks and previously
        # paused sessions. They have no safe per-day attribution in old DB.
        undated_seconds += _safe_seconds(getattr(task, 'time_spent', 0))

        for entry in getattr(task, 'history', ()) or ():
            when = _as_report_time(getattr(entry, 'timestamp', None), tz, local_tz)
            if when is None or not (start <= when.date() <= end):
                continue
            day = when.date()
            action = str(getattr(entry, 'action', '') or '')
            lower = action.casefold().strip()
            seconds = _spent_seconds(action)
            if seconds:
                date_secs[day] += seconds
                client_date_seconds[(day, client)] += seconds
            if lower.startswith('этап завершен') or lower.startswith('этап завершён'):
                date_completed[day] += 1
            elif lower.startswith('задача завершена и отправлена в архив'):
                date_completed[day] += 1
                closed += 1
            elif 'отправлена в архив' in lower or 'отправлен в архив' in lower:
                # Cancelled/closed task is not the same as a successful stage.
                closed += 1
            if lower.startswith('взято в работу'):
                date_sessions[day] += 1

        if status == 'В работе':
            session = _current_session_start(getattr(task, 'active_since', ''), local_tz)
            if session is not None:
                session = session.astimezone(tz)
                cursor = max(session, datetime.combine(start, time.min, tzinfo=tz))
                if cursor < now:
                    while cursor < now:
                        boundary = datetime.combine(cursor.date() + timedelta(days=1), time.min, tzinfo=tz)
                        stop = min(now, boundary)
                        seconds = max(0, int((stop - cursor).total_seconds()))
                        date_secs[cursor.date()] += seconds
                        client_date_seconds[(cursor.date(), client)] += seconds
                        cursor = stop

    daily = tuple(DayRecord(
        day=start + timedelta(days=i),
        minutes=date_secs[start + timedelta(days=i)] // 60,
        completed=date_completed[start + timedelta(days=i)],
        created=0,  # No trustworthy creation timestamp in Task; not displayed.
        sessions=date_sessions[start + timedelta(days=i)],
    ) for i in range(period))
    total = sum(d.minutes for d in daily)
    active_days = sum(d.minutes > 0 for d in daily)
    peak = max(daily, key=lambda d: d.minutes) if total else None
    # Reconcile sub-minute residuals per day so the client bars sum to the
    # SAME displayed minutes as the daily trend, even with parallel sessions.
    by_day = defaultdict(list)
    for (day, client), seconds in client_date_seconds.items():
        by_day[day].append((client, seconds))
    total_per_client = defaultdict(int)
    for day, entries in by_day.items():
        available = date_secs[day] // 60
        assigned = sum(seconds // 60 for _, seconds in entries)
        for client, seconds in entries:
            total_per_client[client] += seconds // 60
        # Extra whole minutes come from combined sub-minute remainders.
        remainders = sorted(entries, key=lambda pair: (-(pair[1] % 60), pair[0].casefold()))
        for client, _ in remainders[:max(0, available - assigned)]:
            total_per_client[client] += 1
    client_minutes = sorted(
        ((client, minutes) for client, minutes in total_per_client.items() if minutes > 0),
        key=lambda item: (-item[1], item[0].casefold()),
    )
    return AnalyticsSnapshot(
        period=period,
        daily=daily,
        total_minutes=total,
        completed=sum(d.completed for d in daily),
        closed=closed,
        sessions=sum(d.sessions for d in daily),
        active_days=active_days,
        average_minutes=round(total / active_days) if active_days else 0,
        peak_day=peak.day if peak else None,
        peak_minutes=peak.minutes if peak else 0,
        distribution=counts,
        clients=tuple(client_minutes),
        undated_seconds=undated_seconds,
        distinct_tasks=len(tasks),
    )
