"""Pure model for two pre-existing TaskTimer question dialogs (DEMO ONLY)."""
from __future__ import annotations
from dataclasses import dataclass

MODE_SUCCESS = 'success'
MODE_COMPLETE = 'complete'

@dataclass(frozen=True)
class ConfirmationState:
    mode: str
    heading: str
    question: str
    explanation: str
    primary_label: str
    task_title: str
    client: str
    badge: str
    warning: bool

DEMO_TASK = 'Обновление конфигурации Бухгалтерия 3.0'
DEMO_CLIENT = 'ООО «Север»'

def make_state(mode: str = MODE_SUCCESS, *, long_name: bool = False) -> ConfirmationState:
    if mode not in (MODE_SUCCESS, MODE_COMPLETE):
        raise ValueError('Unknown visual preview state')
    title = ('Подготовка обновления конфигурации бухгалтерии, '
             'проверка обменов и восстановление регламентных заданий'
             if long_name else DEMO_TASK)
    if mode == MODE_SUCCESS:
        return ConfirmationState(
            mode=mode,
            heading='Успешное выполнение',
            question='Отметить текущий этап как выполненный?',
            explanation='Статус этапа изменится после подтверждения в рабочей версии.',
            primary_label='Отметить этап',
            task_title=title,
            client=DEMO_CLIENT,
            badge='ЭТАП ЗАДАЧИ',
            warning=False,
        )
    return ConfirmationState(
        mode=mode,
        heading='Завершение задачи',
        question='Перенести задачу в завершённые?',
        explanation='В рабочей версии это изменит данные тестового профиля.',
        primary_label='Завершить задачу',
        task_title=title,
        client=DEMO_CLIENT,
        badge='ЗАВЕРШЕНИЕ',
        warning=True,
    )

def demo_feedback(choice: str) -> str:
    if choice == 'confirm':
        return 'ДЕМО · выбор подтверждён, данные не изменены'
    if choice == 'cancel':
        return 'ДЕМО · действие отменено, данные не изменены'
    raise ValueError('Unknown action')
