"""Approved TaskTimer V4 confirmation visuals for existing TEST actions.

This layer returns a decision only. Existing TaskTimer events and controllers
retain exclusive responsibility for changing task data.
"""
from __future__ import annotations

from dataclasses import replace

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QLabel, QWidget

from visual_task_confirm_v4.demo_model import MODE_COMPLETE, MODE_SUCCESS, make_state
from visual_task_confirm_v4.window import TaskConfirmationPreview
from unified_v4.profile_mode import ui_text


class LiveTaskConfirmationV4(TaskConfirmationPreview):
    """Same accepted layout as visual preview, with modal Yes/No semantics."""

    def __init__(self, task, mode: str, parent: QWidget):
        if mode not in (MODE_SUCCESS, MODE_COMPLETE):
            raise ValueError('Unsupported task confirmation mode')
        state = make_state(mode)
        title = str(getattr(task, 'task', '') or 'Без названия')
        client = str(getattr(task, 'client', '') or 'Без клиента')
        explanation = (
            'Подтверждение отметит текущий этап в тестовом профиле.'
            if mode == MODE_SUCCESS else
            'Подтверждение перенесет задачу в завершенные в тестовом профиле.'
        )
        state = replace(state, task_title=title, client=client, explanation=ui_text(explanation))
        super().__init__(state)
        # Preserve frameless dialog and approved close button; make it a modal
        # child of the live test workspace so it stays on top of the V4 window.
        self.setParent(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle(ui_text('TaskTimer 4.0 - Task confirmation - TEST MODE'))
        self.setObjectName('liveTaskConfirmationV4')
        badge = self.findChild(QLabel, 'taskConfirmBadge')
        if badge is not None:
            badge.setText(ui_text('TEST MODE'))
        self.status.setText(ui_text('TEST MODE - changes only after confirmation'))
        self.status.setToolTip('Действие выполняется только после подтверждения')

    def _choose(self, choice: str) -> None:
        if choice == 'confirm':
            self.last_choice = 'confirm'
            self.accept()
        elif choice == 'cancel':
            self.last_choice = 'cancel'
            self.reject()
        else:
            raise ValueError('Unsupported task confirmation choice')


def confirm_live_task(parent: QWidget, task, mode: str) -> bool:
    """Return True only after an explicit positive choice; never emit events."""
    if task is None:
        return False
    dialog = LiveTaskConfirmationV4(task, mode, parent)
    return dialog.exec() == QDialog.DialogCode.Accepted
