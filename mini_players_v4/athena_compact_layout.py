"""Pure presentation rules for Хрона small-window live data.

No database, model, network or timer access: the caller supplies the real
CrystalDisplay snapshot. Coordinates follow unmodified approved PNG art.
"""
from __future__ import annotations

import re

CAPSULE_PLATE = (120, 23, 156, 52)
CAPSULE_TITLE = (132, 26, 127, 20)
CAPSULE_VALUE = (132, 50, 127, 22)
OVERVIEW_HEADER = (139, 52, 130, 21)
OVERVIEW_CARDS = ((136, 82, 92, 85), (242, 82, 92, 85), (347, 82, 92, 85))
ART_SIZES = {'capsule': (452, 93), 'overview': (455, 240)}


def shorten_clock(text: str, scale: float) -> str:
    """Compact multi-day countdown without misleading truncation/ellipsis.

    Seconds stay visible for same-day times. At smaller sizes, very long
    deadlines show whole days and hours, never an incomplete timestamp.
    """
    value = str(text).strip()
    match = re.fullmatch(r'(\d+)д\s+(\d{1,2}):(\d{2}):(\d{2})', value)
    if not match:
        return value
    days, hours, minutes, seconds = match.groups()
    if scale <= .75:
        return f'{days}д {int(hours)}ч {int(minutes)}м'
    if scale <= .85:
        return f'{days}д {int(hours):02d}:{minutes}'
    return f'{days}д {int(hours):02d}:{minutes}:{seconds}'


def capsule_lines(view, scale: float):
    title = str(getattr(view, 'name', '') or 'Нет задач').replace('\n', ' ').strip()
    status = str(getattr(view, 'status', '') or '')
    caption = str(getattr(view, 'caption', '') or '')
    value = shorten_clock(str(getattr(view, 'text', '') or '—'), scale)
    if status == 'В работе':
        return f'В работе · {title}', value
    if caption == 'до начала':
        return f'До начала · {title}', value
    if status == 'Время вышло':
        return f'Просрочено · {title}', 'Начало пропущено'
    if status == 'Нет задачи':
        return 'Нет предстоящих задач', '—'
    return title, value


def overview_content(view, scale: float):
    status = str(getattr(view, 'status', '') or '—')
    name = str(getattr(view, 'name', '') or 'Нет задач').replace('\n', ' ').strip()
    caption = str(getattr(view, 'caption', '') or '').strip()
    source_time = str(getattr(view, 'text', '') or '—')
    when = shorten_clock(source_time, scale)
    if scale <= .85:
        day_clock = re.fullmatch(r'(\d+)д\s+(\d{1,2}):(\d{2}):(\d{2})', source_time)
        if day_clock:
            when = f'{day_clock.group(1)}д {int(day_clock.group(2))}ч'
        elif re.fullmatch(r'\d{1,}:\d{2}:\d{2}', source_time):
            when = source_time.rsplit(':', 1)[0]
    when_label = 'В работе' if status == 'В работе' else 'Начало' if caption == 'до начала' else 'Время'
    if scale <= .75:
        status = {'В работе': 'Работа', 'Ожидание': 'Ожидает',
                  'Время вышло': 'Просроч.', 'Нет задачи': 'Нет задач'}.get(status, status)
    heading = {
        'В работе': 'Активная задача',
        'Пауза': 'Приостановленная задача',
        'Ожидание': 'Ближайшая задача',
        'Время вышло': 'Просроченная задача',
        'Нет задачи': 'Нет задач',
    }.get(str(getattr(view, 'status', '')), 'Состояние задачи')
    return (heading, (('Задача', name), (when_label, when), ('Статус', status)))


def overview_heading_for_scale(heading: str, scale: float) -> str:
    """Short, meaningful subtitles for the overview's narrow fixed header.

    The full contextual name remains in overview_content(); at 65-85% the
    approved bitmap gives only 85-110 logical pixels for the subtitle.
    Shorten the phrase, never silently abbreviate a task title here.
    """
    if scale > .85:
        return heading
    return {
        'Ближайшая задача': 'Ближайшая',
        'Активная задача': 'Активная',
        'Просроченная задача': 'Просрочена',
        'Состояние задачи': 'Состояние',
    }.get(heading, heading)


def scaled_rect(rect, scale):
    return tuple(round(value * scale) for value in rect)


def layouts_fit_art():
    """Used by static contract tests; all paint primitives inside their art."""
    for scale in (.65, .75, .85, 1.0):
        for mode, rects in [('capsule', (CAPSULE_PLATE, CAPSULE_TITLE, CAPSULE_VALUE)),
                            ('overview', (OVERVIEW_HEADER,) + OVERVIEW_CARDS)]:
            w, h = ART_SIZES[mode]
            for x, y, rw, rh in rects:
                if not (x >= 0 and y >= 0 and rw > 0 and rh > 0 and x + rw <= w and y + rh <= h):
                    return False
                sx, sy, sw, sh = scaled_rect((x, y, rw, rh), scale)
                if sx < 0 or sy < 0 or sx + sw > round(w * scale) + 1 or sy + sh > round(h * scale) + 1:
                    return False
        a, b, c = OVERVIEW_CARDS
        if not (a[0] + a[2] < b[0] and b[0] + b[2] < c[0]):
            return False
    return True
