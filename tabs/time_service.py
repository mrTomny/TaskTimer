#tabs/time_service.py

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional
from contextlib import contextmanager


# ---------------------------------------------------------------------------
# СОСТОЯНИЕ ТАЙМЕРА
# ---------------------------------------------------------------------------

import time as _time
import threading as _threading

_session_anchors = {}
_anchor_lock = _threading.RLock()
_clock_transactions = _threading.local()


def _remember_clock_change(task_id):
    """Remember only the clocks mutated by this thread's current SQL command."""
    frames = getattr(_clock_transactions, 'frames', ())
    if frames and task_id not in frames[-1]:
        frames[-1][task_id] = {k: v for k, v in _session_anchors.items() if k[0] == task_id}


@contextmanager
def active_clock_transaction():
    """Keep in-memory elapsed anchors consistent with SQLite rollback."""
    frames = getattr(_clock_transactions, 'frames', None)
    if frames is None:
        frames = _clock_transactions.frames = []
    before = {}
    frames.append(before)
    try:
        yield
    except BaseException:
        with _anchor_lock:
            for task_id, anchors in before.items():
                for key in list(_session_anchors):
                    if key[0] == task_id:
                        del _session_anchors[key]
                _session_anchors.update(anchors)
        raise
    finally:
        frames.pop()


def _elapsed_clock():
    # CLOCK_BOOTTIME includes suspend on Linux. Windows' performance counter is
    # monotonic and shared by every view in this process.
    if hasattr(_time, 'CLOCK_BOOTTIME'):
        return _time.clock_gettime(_time.CLOCK_BOOTTIME)
    return _time.perf_counter()


def register_active_clock(task, offset_hours=3, initial_elapsed=None):
    key = (str(task.id), str(getattr(task, 'active_since', '')))
    if not key[1]:
        return
    with _anchor_lock:
        if key in _session_anchors:
            return
        if initial_elapsed is None:
            start = parse_active_since(task.active_since, offset_hours)
            initial_elapsed = max(0, int((now(offset_hours)-start).total_seconds())) if start else 0
        _remember_clock_change(key[0])
        _session_anchors[key] = (_elapsed_clock(), max(0,int(initial_elapsed)))


def active_session_seconds(task):
    key = (str(getattr(task,'id','')), str(getattr(task,'active_since','')))
    with _anchor_lock:
        anchor = _session_anchors.get(key)
    if anchor is None:
        return None
    return anchor[1] + max(0,int(_elapsed_clock()-anchor[0]))


def forget_active_clock(task):
    with _anchor_lock:
        _remember_clock_change(str(task.id))
        for key in list(_session_anchors):
            if key[0] == str(task.id):
                del _session_anchors[key]


@dataclass(frozen=True)
class TimerState:
    """
    Результат расчета состояния таймера.

    mode:
        waiting   — ожидание согласованного времени начала
        working   — задача сейчас выполняется
        completed — задача завершена
        expired   — время начала прошло, но задача еще не запущена
        empty     — нет данных для таймера
    """
    mode: str
    seconds: int
    display_text: str
    progress: float
    caption: str


# ---------------------------------------------------------------------------
# ЧАСОВОЙ ПОЯС
# ---------------------------------------------------------------------------

def normalize_tz_offset(value, default: float = 3.0) -> float:
    """
    Безопасно приводит часовой пояс к UTC offset.

    Поддерживает:
        3
        3.0
        "3"
        "3.5"
        -4

    Ограничение:
        UTC-14 ... UTC+14
    """
    try:
        offset = float(value)
    except (TypeError, ValueError):
        offset = default

    return max(-14.0, min(14.0, offset))


def get_timezone(offset_hours) -> timezone:
    """Возвращает timezone для выбранного UTC offset."""
    offset = normalize_tz_offset(offset_hours)
    return timezone(timedelta(hours=offset))


def now(offset_hours) -> datetime:
    """
    Текущее время в выбранном часовом поясе приложения.

    Важно:
    это именно представление текущего момента в выбранном UTC offset,
    а не изменение реального времени системы.
    """
    return datetime.now(get_timezone(offset_hours))


# ---------------------------------------------------------------------------
# DATETIME
# ---------------------------------------------------------------------------

def normalize_datetime(value, offset_hours) -> Optional[datetime]:
    """
    Приводит datetime к выбранному часовому поясу.

    Naive datetime считается записанным именно в выбранном offset.
    Это соответствует текущей модели TaskTimer.
    """
    if not isinstance(value, datetime):
        return None

    tz = get_timezone(offset_hours)

    if value.tzinfo is None:
        return value.replace(tzinfo=tz)

    return value.astimezone(tz)

def datetime_sort_timestamp(value, offset_hours) -> float:
    """
    Возвращает UTC timestamp для безопасной сортировки datetime.

    Naive datetime считается записанным в выбранном часовом поясе.
    Некорректная или отсутствующая дата отправляется в конец списка.
    """
    normalized = normalize_datetime(value, offset_hours)

    if normalized is None:
        return float("inf")

    return normalized.astimezone(timezone.utc).timestamp()

def parse_active_since(value, offset_hours) -> Optional[datetime]:
    """
    Разбирает active_since.

    Важно:
    active_since сохраняется в локальном времени ПК.
    Поэтому naive datetime сначала интерпретируется
    именно как локальное время компьютера, а уже затем
    переводится в выбранный часовой пояс приложения.

    Основной формат:
        YYYY-MM-DD HH:MM:SS

    Дополнительно:
        ISO datetime
    """
    if not value:
        return None

    if isinstance(value, datetime):
        dt = value

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.now().astimezone().tzinfo)

        return dt.astimezone(get_timezone(offset_hours))

    text = str(value).strip()

    if not text:
        return None

    local_tz = datetime.now().astimezone().tzinfo

    try:
        dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")

        dt = dt.replace(tzinfo=local_tz)

        return dt.astimezone(
            get_timezone(offset_hours)
        )

    except ValueError:
        pass

    try:
        dt = datetime.fromisoformat(text)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=local_tz)

        return dt.astimezone(
            get_timezone(offset_hours)
        )

    except ValueError:
        return None


# ---------------------------------------------------------------------------
# ФОРМАТИРОВАНИЕ
# ---------------------------------------------------------------------------

def format_countdown(total_seconds: int) -> str:
    """
    Форматирует обратный отсчет.

    До суток:
        01:23:45

    С сутками:
        2д 03:15:20
    """
    total_seconds = max(0, int(total_seconds))

    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    if days:
        return f"{days}д {hours:02d}:{minutes:02d}:{seconds:02d}"

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_time_spent(total_seconds: int) -> str:
    """
    Красивое отображение затраченного времени.

    0       -> 0м
    45 сек  -> 0м
    72 мин  -> 1ч 12м
    """
    total_seconds = max(0, int(total_seconds))

    if total_seconds == 0:
        return "0м"

    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60

    if hours > 0:
        return f"{hours}ч {minutes}м"

    return f"{minutes}м"


def format_elapsed_hms(total_seconds: int) -> str:
    """Форматирование затраченного времени в HH:MM:SS."""
    total_seconds = max(0, int(total_seconds))

    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


# ---------------------------------------------------------------------------
# ЗАТРАЧЕННОЕ ВРЕМЯ
# ---------------------------------------------------------------------------

def calculate_dynamic_time(task, tz_offset) -> tuple[int, str]:
    """
    Возвращает:

        (количество секунд, строка HH:MM:SS)

    Для задачи "В работе":
        time_spent + текущее время после active_since

    Для остальных:
        только сохраненное task.time_spent
    """
    if not task:
        return 0, "00:00"

    try:
        base_spent = max(
            0,
            int(getattr(task, "time_spent", 0) or 0)
        )
    except (TypeError, ValueError):
        base_spent = 0

    total_spent = base_spent

    status = str(getattr(task, "status", ""))

    if status == "В работе":
        active_since = parse_active_since(
            getattr(task, "active_since", ""),
            tz_offset
        )

        if active_since:
            current = now(tz_offset)
            elapsed = active_session_seconds(task)
            if elapsed is None:
                elapsed = max(0, int((current - active_since).total_seconds()))
            total_spent += elapsed

    return total_spent, format_elapsed_hms(total_spent)


# ---------------------------------------------------------------------------
# ОБРАТНЫЙ ОТСЧЕТ ДО НАЧАЛА
# ---------------------------------------------------------------------------

def calculate_countdown(
    deadline,
    tz_offset
) -> tuple[int, float]:
    """
    Возвращает:

        remaining_seconds
        progress

    Пока согласованное время не наступило:
        progress = 0

    После наступления:
        progress = 1
    """
    end = normalize_datetime(deadline, tz_offset)

    if end is None:
        return 0, 0.0

    current = now(tz_offset)
    remaining = int((end - current).total_seconds())

    if remaining <= 0:
        return 0, 1.0

    return remaining, 0.0


# ---------------------------------------------------------------------------
# ЕДИНОЕ СОСТОЯНИЕ ТАЙМЕРА ДЛЯ DASHBOARD
# ---------------------------------------------------------------------------

def get_timer_state(task, tz_offset) -> TimerState:
    """
    Главная функция для UI.

    Используется рабочим интерфейсом TaskTimer 4.0.

    Логика:

    1. Нет задачи
       -> пустой таймер.

    2. В работе
       -> показываем затраченное время.
       deadline здесь не нужен.

    3. Завершено
       -> показываем сохраненное итоговое время.

    4. Ожидание / Время вышло
       -> deadline считается согласованным временем начала.
    """
    if not task:
        return TimerState(
            mode="empty",
            seconds=0,
            display_text="--:--:--",
            progress=0.0,
            caption="нет задачи",
        )

    status = str(
        getattr(task, "status", "Ожидание")
    )

    # ------------------------------------------------------------------
    # ЗАДАЧА В РАБОТЕ
    # ------------------------------------------------------------------
    if status == 'Пауза':
        seconds, _ = calculate_dynamic_time(task, tz_offset)
        return TimerState(mode='paused', seconds=seconds,
                          display_text=format_elapsed_hms(seconds), progress=0.0, caption='пауза')

    if status == "В работе":
        seconds, _ = calculate_dynamic_time(
            task,
            tz_offset
        )

        return TimerState(
            mode="working",
            seconds=seconds,
            display_text=format_elapsed_hms(seconds),
            progress=1.0,
            caption="в работе",
        )

    # ------------------------------------------------------------------
    # ЗАВЕРШЕННАЯ ЗАДАЧА
    # ------------------------------------------------------------------
    if status in {
        "Завершено",
        "Успешно",
        "Выполнено",
    }:
        try:
            seconds = max(
                0,
                int(getattr(task, "time_spent", 0) or 0)
            )
        except (TypeError, ValueError):
            seconds = 0

        return TimerState(
            mode="completed",
            seconds=seconds,
            display_text=format_elapsed_hms(seconds),
            progress=1.0,
            caption="завершено",
        )

    # ------------------------------------------------------------------
    # ОЖИДАНИЕ
    # ------------------------------------------------------------------
    deadline = getattr(task, "deadline", None)

    if not isinstance(deadline, datetime):
        return TimerState(
            mode="empty",
            seconds=0,
            display_text="--:--:--",
            progress=0.0,
            caption="нет времени",
        )

    end = normalize_datetime(
        deadline,
        tz_offset
    )

    if end is None:
        return TimerState(
            mode="empty",
            seconds=0,
            display_text="--:--:--",
            progress=0.0,
            caption="нет времени",
        )

    current = now(tz_offset)
    remaining = int(
        (end - current).total_seconds()
    )

    # ------------------------------------------------------------------
    # ВРЕМЯ НАЧАЛА УЖЕ ПРОШЛО
    # ------------------------------------------------------------------
    if remaining <= 0:
        return TimerState(
            mode="expired",
            seconds=0,
            display_text="00:00:00",
            progress=1.0,
            caption="время начала",
        )

    # ------------------------------------------------------------------
    # ДО СОГЛАСОВАННОГО НАЧАЛА
    # ------------------------------------------------------------------
    visual_window = 60 * 60
    progress = max(0.0, min(1.0, 1.0 - (remaining / visual_window)))

    return TimerState(
        mode="waiting",
        seconds=remaining,
        display_text=format_countdown(remaining),
        progress=progress,
        caption="до начала",
    )
    
# ---------------------------------------------------------------------------
# СОВМЕСТИМЫЙ ОТСЧЁТ ДЛЯ СТАРЫХ ИНТЕРФЕЙСОВ
# ---------------------------------------------------------------------------

def calculate_countdown_status(deadline_dt, current_time) -> str:
    """
    Формирует строку обратного отсчёта для старых интерфейсов.

    Поведение намеренно сохраняется таким же, как было в utils.py:

        будущее:
            ⏳ 01:23:45
            ⏳ 2д 03:15:20

        прошедшее:
            Время вышло!
    """
    if not isinstance(deadline_dt, datetime):
        return ""

    if not isinstance(current_time, datetime):
        return ""

    try:
        time_diff = deadline_dt - current_time
        total_sec = int(time_diff.total_seconds())
    except (TypeError, ValueError):
        return ""

    if total_sec < 0:
        return "Время вышло!"

    days, remainder = divmod(total_sec, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    if days > 0:
        return f"⏳ {days}д {hours:02d}:{minutes:02d}:{seconds:02d}"

    return f"⏳ {hours:02d}:{minutes:02d}:{seconds:02d}"
