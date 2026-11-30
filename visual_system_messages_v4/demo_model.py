"""Synthetic examples for three Qt message states; no I/O or user data."""
from __future__ import annotations

from dataclasses import dataclass

KINDS = ('info', 'warning', 'error')


@dataclass(frozen=True)
class DemoMessage:
    kind: str
    heading: str
    title: str
    text: str
    details: str
    accent: str
    symbol: str


MESSAGES = {
    'info': DemoMessage(
        kind='info', heading='ИНФОРМАЦИЯ', title='Настройки сохранены',
        text='Изменения параметров успешно применены в демонстрационном примере.',
        details='', accent='#C78B61', symbol='i',
    ),
    'warning': DemoMessage(
        kind='warning', heading='ПРЕДУПРЕЖДЕНИЕ', title='Скриншот не найден',
        text='Выбранный пример файла недоступен. Проверьте путь и повторите действие.',
        details='', accent='#D6A461', symbol='!',
    ),
    'error': DemoMessage(
        kind='error', heading='ОШИБКА', title='Не удалось завершить действие',
        text='В демонстрационном примере возникла ошибка. Данные задач не изменены.',
        details='DEMO_ERROR: operation_preview_failed\nComponent: example_only\nReason: synthetic exception\nNo real TaskTimer operation was performed.',
        accent='#D27B78', symbol='!',
    ),
}


def make_message(kind: str = 'info', *, long_text: bool = False) -> DemoMessage:
    if kind not in MESSAGES:
        raise ValueError(f'Unknown demo message kind: {kind}')
    base = MESSAGES[kind]
    if not long_text:
        return base
    return DemoMessage(
        kind=base.kind,
        heading=base.heading,
        title=base.title,
        text=(base.text + ' ') * 4 + 'Проверьте перенос строк и прокрутку длинного текста.',
        details=base.details,
        accent=base.accent,
        symbol=base.symbol,
    )


def copyable_text(message: DemoMessage) -> str:
    """Only synthetic strings may be passed to clipboard in this preview."""
    lines = [message.title, message.text]
    if message.details:
        lines.append(message.details)
    return '\n\n'.join(lines)
