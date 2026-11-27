"""Pure demo state for the existing close / tray / cancel decision contract.

Source of UX options: TaskTimer.py closeEvent (legacy 3.1.1), adapted ONLY
for visual evaluation. Nothing in this module reads running tasks or profiles.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ExitDemoState:
    """Stand-alone test values, not TaskTimer runtime data."""

    tray_available: bool = True
    show_exit_warning: bool = True
    incomplete_tasks: int = 3

    def __post_init__(self):
        if self.incomplete_tasks < 0:
            raise ValueError('incomplete_tasks must be nonnegative')

    @property
    def show_task_warning(self) -> bool:
        return self.show_exit_warning and self.incomplete_tasks > 0

    @property
    def task_hint(self) -> str:
        if not self.show_task_warning:
            return 'Демонстрационное состояние: предупреждение не требуется.'
        return ('При полном выходе таймеры и напоминания остановятся. '
                'Есть незавершённые задачи.')

    @property
    def available_actions(self) -> tuple[str, ...]:
        if self.tray_available:
            return ('tray', 'quit', 'cancel')
        return ('quit', 'cancel')


DEMO_CHOICES = {
    'tray': 'ДЕМО: выбран вариант «Свернуть в трей». Приложение не свёрнуто.',
    'quit': 'ДЕМО: выбран вариант «Закрыть полностью». Выход не выполнялся.',
    'cancel': 'ДЕМО: выбран вариант «Отмена». Приложение не изменено.',
}
