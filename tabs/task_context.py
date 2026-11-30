from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class TaskContext:
    """
    Глобальный контекст выбранной задачи.

    selected_task_id:
        ID задачи, которую пользователь выделил в интерфейсе.

    source:
        Источник выбора задачи:
        v3
        classic
        modern
        tasks
        calendar
        archive
        unknown
    """

    selected_task_id: Optional[str] = None
    source: str = "unknown"

    def select_task(self, task_id, source: str = "unknown") -> None:
        """
        Устанавливает текущую выбранную задачу.
        """
        if task_id is None:
            self.clear()
            return

        task_id = str(task_id).strip()

        if not task_id:
            self.clear()
            return

        self.selected_task_id = task_id
        self.source = str(source or "unknown")

    def clear(self) -> None:
        """
        Сбрасывает текущую выбранную задачу.
        """
        self.selected_task_id = None
        self.source = "unknown"

    def has_task(self) -> bool:
        """
        Проверяет, выбрана ли задача.
        """
        return bool(self.selected_task_id)

    def get_task_id(self) -> Optional[str]:
        """
        Возвращает ID выбранной задачи.
        """
        return self.selected_task_id


# Единый экземпляр контекста для всего приложения.
task_context = TaskContext()