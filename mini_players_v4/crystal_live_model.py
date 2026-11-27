"""Pure Crystal display model: existing TaskTimer timing functions, no new clocks.

Time semantics are not a fixed-duration countdown: awaiting a task shows time
until agreed start; while working the value means actual elapsed work time.
An estimated percentage must never be invented from wall clock time.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from tabs.time_service import get_timer_state, calculate_dynamic_time, normalize_datetime

@dataclass(frozen=True)
class CrystalDisplay:
    name: str
    client: str
    text: str
    caption: str
    spent: str
    next_at: str
    progress_text: str
    checklist_ratio: float | None
    status: str
    task_id: str | None


def display_for_task(task, tz_offset=3) -> CrystalDisplay:
    if task is None:
        return CrystalDisplay('Задача не выбрана', '', '--:--:--', 'выберите задачу',
                              '00:00:00', '—', '—', None, 'Нет задачи', None)
    state = get_timer_state(task, tz_offset)
    _, spent = calculate_dynamic_time(task, tz_offset)
    deadline = getattr(task, 'agreed_deadline', None) or getattr(task, 'deadline', None)
    deadline = normalize_datetime(deadline,tz_offset)
    next_at = deadline.strftime('%H:%M') if isinstance(deadline, datetime) else '—'
    subtasks = getattr(task, 'subtasks', None) or []
    if subtasks:
        count = len(subtasks)
        done = sum(bool(item.get('completed', False)) for item in subtasks if isinstance(item, dict))
        label = f'{done}/{count}'
        ratio = done / count
    else:
        label,ratio='—',None
    return CrystalDisplay(str(getattr(task,'task','') or 'Без названия'),
                          str(getattr(task,'client','') or ''),
                          state.display_text, state.caption, spent, next_at,
                          label, ratio, {'working':'В работе','paused':'Пауза',
                                         'expired':'Время вышло','waiting':'Ожидание'}.get(
                                             state.mode, str(getattr(task, 'status', 'Ожидание'))),
                          str(getattr(task, 'id','') or ''))
