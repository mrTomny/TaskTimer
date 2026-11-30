"""Deterministic, immutable analytics demonstration data. Never reads TaskTimer files."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

TODAY = date(2026, 11, 3)  # frozen visual reference; never presented as a live clock
PERIODS = (7, 30, 90)

@dataclass(frozen=True)
class DayRecord:
    day: date
    minutes: int
    completed: int
    created: int
    sessions: int

@dataclass(frozen=True)
class TaskRecord:
    title: str
    client: str
    status: str
    minutes: int

# Deterministic local fixtures, not random and not from production.
DAYS: tuple[DayRecord, ...] = tuple(
    DayRecord(
        day=TODAY - timedelta(days=i),
        minutes=(0 if (TODAY-timedelta(days=i)).weekday() == 6 else
                 68 + ((i * 37 + 19) % 169) + (25 if i % 9 == 0 else 0)),
        completed=0 if i % 11 == 0 else (i * 7 + 3) % 5,
        created=(i * 5 + 2) % 4,
        sessions=0 if (TODAY-timedelta(days=i)).weekday() == 6 else 1+(i*3)%4,
    ) for i in range(119, -1, -1)
)

TASKS: tuple[TaskRecord, ...] = (
    TaskRecord('Обновление 1С', 'МКС Групп', 'active', 225),
    TaskRecord('Отправка ЭДО', 'Бизнес Технологии', 'active', 91),
    TaskRecord('Проверка базы', 'Контроль', 'done', 128),
    TaskRecord('Регламентные задания', 'Системы', 'overdue', 72),
    TaskRecord('Настройка печати', 'Офис', 'waiting', 36),
    TaskRecord('Диагностика сервера', 'Инфраструктура', 'done', 185),
    TaskRecord('Настройка резервирования', 'Инфраструктура', 'done', 142),
    TaskRecord('Обработка заявок', 'МКС Групп', 'waiting', 56),
    TaskRecord('Проверка обновлений', 'Системы', 'active', 118),
    TaskRecord('Сверка данных', 'Контроль', 'done', 84),
    TaskRecord('Проверка обмена', 'Бизнес Технологии', 'done', 92),
    TaskRecord('Инвентаризация', 'Офис', 'waiting', 61),
)
STATUS_NAMES = {'done':'Завершено', 'active':'В работе', 'waiting':'Ожидание', 'overdue':'Просрочено'}
STATUS_COLORS = {'done':'#5BD49B', 'active':'#EAA069', 'waiting':'#98A2B7', 'overdue':'#EE7D79'}


def period_days(period: int, *, end: date = TODAY) -> tuple[DayRecord, ...]:
    if period not in PERIODS: raise ValueError('Неподдерживаемый демонстрационный период')
    start = end - timedelta(days=period-1)
    return tuple(d for d in DAYS if start <= d.day <= end)


def format_duration(minutes: int) -> str:
    if minutes < 0: raise ValueError('Длительность не может быть отрицательной')
    return f'{minutes // 60:02}:{minutes % 60:02}'


def period_metrics(period: int) -> dict:
    data = period_days(period)
    total = sum(d.minutes for d in data)
    days_active = sum(d.minutes > 0 for d in data)
    completed = sum(d.completed for d in data)
    created = sum(d.created for d in data)
    total_sessions = sum(d.sessions for d in data)
    peak = max(data, key=lambda row: row.minutes)
    return {
        'total_minutes': total,
        'total_label': format_duration(total),
        'daily_average': format_duration(round(total / max(1, days_active))),
        'completed': completed,
        'created': created,
        'sessions': total_sessions,
        'active_days': days_active,
        'peak_date': peak.day,
        'peak_minutes': peak.minutes,
        'daily': data,
    }


def task_distribution(tasks: tuple[TaskRecord, ...] = TASKS) -> dict[str,int]:
    return {key:sum(task.status == key for task in tasks) for key in STATUS_NAMES}


def client_distribution(tasks: tuple[TaskRecord, ...] = TASKS) -> tuple[tuple[str,int], ...]:
    clients: dict[str,int] = {}
    for task in tasks: clients[task.client] = clients.get(task.client, 0) + task.minutes
    return tuple(sorted(clients.items(), key=lambda pair:(-pair[1],pair[0])))


def date_caption(day: date) -> str:
    months=('января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря')
    return f'{day.day} {months[day.month-1]}'
