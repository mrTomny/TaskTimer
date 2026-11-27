"""Pure demo data and action contract, independent from TaskTimer services.

Action numbers correspond to the legacy CustomToast contract for future UI
integration; this preview intentionally never calls those actions.
"""
from dataclasses import dataclass

ACTION_CODES = {
    'silence': 0,
    'work': 1,
    'reschedule': 3,
    'postpone': 4,
}

DEMO_FEEDBACK = {
    'silence': 'ДЕМО · отключение звука не выполняется',
    'work': 'ДЕМО · задача не запускается',
    'reschedule': 'ДЕМО · перенос задачи не выполняется',
    'postpone': 'ДЕМО · время не изменяется',
}

@dataclass(frozen=True)
class DeadlineDemoState:
    client: str = 'ООО «Север»'
    title: str = 'Обновление конфигурации Бухгалтерия 3.0'
    due: str = '05.11.2026 · 17:20'
    overdue_minutes: int = 17

    def __post_init__(self):
        if self.overdue_minutes < 0:
            raise ValueError('Overdue minutes cannot be negative')

    @property
    def lateness(self) -> str:
        hours, minutes = divmod(self.overdue_minutes, 60)
        return (f'Просрочено: {hours} ч {minutes:02d} мин' if hours
                else f'Просрочено: {minutes} мин')


def make_demo_state(name: str) -> DeadlineDemoState:
    if name == 'standard':
        return DeadlineDemoState()
    if name == 'long':
        return DeadlineDemoState(
            client='Группа компаний «Меридиан и партнёры»',
            title='Подготовить итоговый отчёт об обновлении нескольких информационных баз и согласовать результаты с клиентом',
            due='05.11.2026 · 17:20', overdue_minutes=135)
    if name == 'short':
        return DeadlineDemoState(client='ИП Ларина', title='Проверить обмен',
                                 due='05.11.2026 · 17:35', overdue_minutes=2)
    raise ValueError(f'Unknown demo state: {name}')
