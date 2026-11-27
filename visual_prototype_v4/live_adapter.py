"""Read-only formatting/adaptation of existing TaskTimer Task models for V4.

No database, Qt or app imports: display values always reflect real records.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
import os
import re

from tabs.time_service import get_timer_state, get_timezone, normalize_datetime
from tabs import time_service


@dataclass(frozen=True)
class LiveTaskView:
    id: str
    title: str
    client: str
    deadline: str
    state: str
    elapsed: str
    planned: str = ''
    percent: int | None = None
    color: str = 'copper'
    is_today: bool = False
    timer_display: str = '00:00:00'
    timer_caption: str = 'ЗАТРАЧЕНО'
    timer_mode: str = 'empty'
    tag_color: str = ''


def order_live_task_views(views):
    from datetime import datetime
    """Stable display priority: overdue, working, waiting, then other states.

    Sort only view objects by display status, then by nearest deadline.
    Repository storage order remains unchanged. Missing deadlines are last.
    """
    priority = {
        'Просрочено': 0,
        'В работе': 1,
        'Пауза': 1,
        'Ожидает': 2,
        'План': 3,
        'Готово': 4,
    }
    def deadline_key(view):
        raw = getattr(view, 'deadline', None)
        if isinstance(raw, datetime):
            return raw.replace(tzinfo=None)
        if isinstance(raw, str):
            try:
                return datetime.strptime(raw, '%d.%m.%Y %H:%M')
            except ValueError:
                pass
        return datetime.max

    return sorted(views, key=lambda view: (priority.get(view.state, 5), deadline_key(view)))


def spent_seconds(task, now=None):
    now = now or datetime.now()
    # Stored active_since timestamps are naive application-wall-time values.
    if now.tzinfo is not None:
        now = now.replace(tzinfo=None)
    seconds = max(0, int(getattr(task, 'time_spent', 0) or 0))
    active = getattr(task, 'active_since', '')
    if active:
        try:
            began = datetime.strptime(str(active), '%Y-%m-%d %H:%M:%S')
            seconds += max(0, int((now - began).total_seconds()))
        except (ValueError, TypeError, OverflowError):
            pass
    return seconds


def hms(seconds):
    seconds = max(0, int(seconds))
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


def view_task(task, now=None, tz_offset=3):
    explicit_now = now is not None
    app_tz = get_timezone(tz_offset)
    if now is None:
        now = time_service.now(tz_offset)
    elif now.tzinfo is None:
        # Test fixtures and existing DB records express application wall time.
        now = now.replace(tzinfo=app_tz)
    else:
        now = now.astimezone(app_tz)
    # The operating deadline must match the existing scheduler/countdown, not
    # an historical agreed_deadline retained for records.
    due = getattr(task, 'deadline', None) or getattr(task, 'agreed_deadline', None)
    timer = get_timer_state(task, tz_offset)
    caption = {
        'waiting': 'ДО НАЧАЛА',
        'working': 'ЗАТРАЧЕНО',
        'paused': 'ЗАТРАЧЕНО',
        'completed': 'ЗАТРАЧЕНО',
        'expired': 'ВРЕМЯ ВЫШЛО',
        'empty': 'НЕТ ВРЕМЕНИ',
    }[timer.mode]
    raw_status = str(getattr(task, 'status', 'Ожидание') or 'Ожидание')
    state = {'Ожидание': 'Ожидает', 'Время вышло': 'Просрочено', 'Выполнено': 'Готово',
             'Завершено': 'Готово', 'Успешно': 'Готово'}.get(raw_status, raw_status)
    due_in_app_tz = normalize_datetime(due, tz_offset)
    # A scheduled start passing must never replace a working/paused state.
    if raw_status in ('Ожидание', 'Время вышло') and due_in_app_tz is not None:
        state = 'Просрочено' if due_in_app_tz <= now else 'Ожидает'
    if state not in {'В работе','Пауза','Ожидает','Просрочено','Готово','План'}:
        state = 'Ожидает'
    checks = list(getattr(task, 'subtasks', []) or [])
    done = sum(bool(t.get('completed', False)) for t in checks if isinstance(t, dict))
    complete = int(done * 100 / len(checks)) if checks else None
    return LiveTaskView(
        id=str(getattr(task,'id','')),
        title=str(getattr(task,'task','') or 'Без названия'),
        client=str(getattr(task,'client','') or 'Без клиента'),
        deadline=due_in_app_tz.strftime('%d.%m.%Y %H:%M') if due_in_app_tz else '—',
        state=state, elapsed=(timer.display_text if timer.mode in ('working','paused') and not explicit_now else hms(spent_seconds(task,now))),
        tag_color=str(getattr(task,'color','') or ''),
        percent=complete, color=('green' if state in ('Готово','В работе') else
                                 'red' if state=='Просрочено' else 'copper'),
        is_today=due_in_app_tz is not None and due_in_app_tz.date()==now.date(),
        timer_display=timer.display_text, timer_caption=caption, timer_mode=timer.mode,
    )


def history_rows(task, limit=12, tz_offset=None):
    events = getattr(task,'history',[]) or []
    result = []
    for item in reversed(events):
        timestamp = getattr(item,'timestamp',None)
        label = getattr(item,'action',None)
        if label is None: label = str(item)
        if isinstance(timestamp,datetime) and tz_offset is not None:
            # Legacy history was written in the PC zone; deadlines use app wall time.
            if timestamp.tzinfo is None:timestamp=timestamp.astimezone()
            timestamp=timestamp.astimezone(get_timezone(tz_offset))
        time = timestamp.strftime('%H:%M') if isinstance(timestamp,datetime) else '—'
        result.append((time, str(label)))
    return result if limit is None else result[:limit]


SCREENSHOT_RE = re.compile(r'\[Скриншот-отчет:\s*([^\]\r\n]+)\]',re.IGNORECASE)

def screenshot_paths(task):
    """Read original TaskTimer screenshot marker, no invented attachments."""
    raw = unescape(str(getattr(task,'notes','') or ''))
    paths = []
    for value in SCREENSHOT_RE.findall(raw):
        name=value.strip().strip('"')
        if name and name not in paths:paths.append(name)
    return paths


def file_info(path):
    name=Path(path.replace('\\','/')).name or 'Файл'
    if not os.path.isfile(path):return name,'Файл недоступен',False
    size=os.path.getsize(path)
    return name, f'{size/1024:.0f} КБ', True
