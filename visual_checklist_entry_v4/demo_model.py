"""Local-only demonstration data and validation for the V4 checklist dialog.

This module deliberately never imports TaskTimer services, persistence or events.
The real application is not modified by this preview.
"""
from __future__ import annotations
from dataclasses import dataclass

SAMPLE_TASK = 'Обновление конфигурации Бухгалтерия 3.0'
SAMPLE_ITEM = 'Проверить обмен документами после обновления'
LONG_ITEM = (
    'Проверить справочники, права пользователей и обмен электронными документами '
    'после обновления базы на контрольном стенде, результаты зафиксировать в заметках'
)

@dataclass(frozen=True)
class PreviewState:
    task: str
    text: str
    kind: str = 'default'


def make_state(kind: str = 'default') -> PreviewState:
    if kind == 'default':
        return PreviewState(SAMPLE_TASK, SAMPLE_ITEM, kind)
    if kind == 'empty':
        return PreviewState(SAMPLE_TASK, '', kind)
    if kind == 'long':
        return PreviewState(SAMPLE_TASK, LONG_ITEM, kind)
    raise ValueError(f'Unsupported demo state: {kind}')


def clean_entry(text: str) -> str:
    """Mirror the existing single-line QInputDialog's text.strip() semantics."""
    return text.strip()


def can_add(text: str) -> bool:
    return bool(clean_entry(text))


def status_after_add(text: str) -> str:
    if not can_add(text):
        return 'Введите название пункта'
    return 'ДЕМО · пункт подготовлен, данные не сохранены'
