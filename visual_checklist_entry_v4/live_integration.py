"""Connect the approved checklist-entry UI to existing TEST actions.

Pure dialog bridge: returns the user's choice, does not write or emit events.
The original LiveWorkspaceV4 handler remains the only checklist writer.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QLabel, QWidget

from visual_checklist_entry_v4.demo_model import PreviewState, can_add, clean_entry
from visual_checklist_entry_v4.window import ChecklistEntryPreview


class LiveChecklistEntryV4(ChecklistEntryPreview):
    """Approved 444x258 checklist dialog with TEST accept/reject semantics."""

    def __init__(self, task, parent: QWidget):
        title = str(getattr(task, 'task', '') or 'Без названия')
        super().__init__(PreviewState(task=title, text='', kind='empty'))
        self.accepted_text: str | None = None
        self.setParent(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle('TaskTimer 4.0 - Checklist entry - TEST MODE')
        self.setObjectName('liveChecklistEntryV4')
        badge = self.findChild(QLabel, 'checklistBadge')
        if badge is not None:
            badge.setText('TEST MODE')
        self.feedback.setText('●  TEST MODE · изменения только после подтверждения')
        self.feedback.setToolTip('Добавление выполняет существующий обработчик TaskTimer TEST')
        self.entry.setFocus(Qt.FocusReason.OtherFocusReason)

    def _on_text_changed(self, value: str) -> None:
        super()._on_text_changed(value)
        self.feedback.setText('●  TEST MODE · изменения только после подтверждения')

    def _preview_add(self) -> None:
        # Both the Add button and Enter are already bound to this method by
        # the approved preview. Do not create another connection or emit here.
        text = self.entry.text()
        if not can_add(text):
            self._set_feedback('Введите название пункта', 'error')
            return
        self.accepted_text = clean_entry(text)
        self.accept()


def prompt_live_checklist_entry(parent: QWidget, task) -> str | None:
    """Return a trimmed line only when explicitly accepted; otherwise None."""
    if task is None:
        return None
    dialog = LiveChecklistEntryV4(task, parent)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.accepted_text
    return None
