"""Local demo-only models for Mini Players V4.

No imports outside dataclasses. No storage, network or TaskTimer integration.
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class TaskSnapshot:
    title: str
    remaining: str
    spent: str
    deadline: str
    progress: int
    subtitle: str


@dataclass(frozen=True)
class AthenaSummary:
    prompt: str
    total_tasks: int
    completed: int
    urgent: int
    next_deadline: str
    mode_label: str


def timer_demo() -> TaskSnapshot:
    return TaskSnapshot(
        title='Обновление базы 1С',
        remaining='01:42:18',
        spent='02:37:42',
        deadline='15:00',
        progress=58,
        subtitle='До окончания',
    )


def athena_demo() -> AthenaSummary:
    return AthenaSummary(
        prompt='Покажи задачи на сегодня',
        total_tasks=8,
        completed=3,
        urgent=2,
        next_deadline='15:00',
        mode_label='Локальная модель',
    )


def athena_quick_actions() -> list[str]:
    return [
        'Открыть задачи',
        'Добавить задачу',
        'План на день',
        'Сводка дня',
    ]


def state_palette() -> dict[str, str]:
    return {
        'Ожидание': '#B278FF',
        'Обработка': '#45A9FF',
        'Готово': '#42D56B',
        'Ошибка': '#FFB146',
    }
