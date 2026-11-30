"""Standalone, non-persistent V4 preview for 'New checklist item'.

No imports from TaskTimer data, events, task repository, or network modules.
"""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import PreviewState, make_state, can_add, clean_entry, status_after_add
from .theme import STYLE

APPROVED_MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def _label(value: str, name: str, *, wrap=False) -> QLabel:
    label = QLabel(value)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    return label


class ChecklistTitleBar(QWidget):
    def __init__(self, host: QDialog):
        super().__init__(host)
        self.host = host
        self._drag = None
        self._mark = QPixmap(str(APPROVED_MARK))
        self.setFixedHeight(38)
        self.close_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть окно'
        )
        self.close_button.setFixedSize(27, 25)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 32, 6)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = max(self.width(), 2)
        gradient = QLinearGradient(0, 0, w, 0)
        for at, col in ((0, '#12151C'), (.57, '#211B20'), (.86, '#965A38'), (1, '#171B23')):
            gradient.setColorAt(at, QColor(col))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, w - 2, 35), 9, 9)
        painter.setPen(QPen(QColor('#C38A60'), 1))
        painter.drawLine(QPointF(w * .70, 1), QPointF(w * .63, 35))
        painter.setPen(QPen(QColor('#58423F'), 1))
        painter.drawLine(1, 37, w - 1, 37)
        if not self._mark.isNull():
            painter.drawPixmap(9, 5, 28, 28, self._mark)
        painter.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        painter.setPen(QColor('#F3F1F2'))
        painter.drawText(QRectF(42, 3, w - 80, 32), Qt.AlignmentFlag.AlignVCenter,
                         'TaskTimer 4.0  |  TOMNY LABS')
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self._drag)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)


class ChecklistEntryPreview(QDialog):
    """Local UI demo: no task is created or updated by the Add button."""
    def __init__(self, state: PreviewState | None = None):
        super().__init__()
        self.demo = state or make_state()
        self.last_preview_value: str | None = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Новый пункт чек-листа · ДЕМО')
        if APPROVED_MARK.is_file():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setFixedSize(444, 258)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('checklistShell')
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        shell_layout.addWidget(ChecklistTitleBar(self))

        body = QWidget()
        body.setObjectName('checklistBody')
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(11, 9, 11, 8)
        body_layout.setSpacing(7)

        heading = QHBoxLayout()
        heading.setSpacing(6)
        heading.addWidget(_label('Новый пункт чек-листа', 'checklistHeading'), 1)
        heading.addWidget(_label('VISUAL DEMO', 'checklistBadge'))
        body_layout.addLayout(heading)

        self.context_label = _label('Задача · ' + self.demo.task, 'checklistSubtitle')
        self.context_label.setToolTip(self.demo.task)
        body_layout.addWidget(self.context_label)

        field_panel = QFrame()
        field_panel.setObjectName('checklistFieldPanel')
        field_layout = QVBoxLayout(field_panel)
        field_layout.setContentsMargins(9, 7, 9, 6)
        field_layout.setSpacing(4)
        field_layout.addWidget(_label('ТЕКСТ ПУНКТА', 'checklistFieldLabel'))
        self.entry = QLineEdit(self.demo.text)
        self.entry.setObjectName('checklistEntry')
        self.entry.setPlaceholderText('Например: проверить корректность обмена')
        self.entry.setClearButtonEnabled(True)
        self.entry.setAccessibleName('Текст нового пункта чек-листа')
        self.entry.setToolTip(self.demo.text)
        field_layout.addWidget(self.entry)
        self.counter = _label('', 'checklistCounter')
        self.counter.setAlignment(Qt.AlignmentFlag.AlignRight)
        field_layout.addWidget(self.counter)
        body_layout.addWidget(field_panel)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.feedback = _label('●  ДЕМО · изменения не сохраняются', 'checklistFeedback')
        self.feedback.setProperty('feedback', 'idle')
        footer.addWidget(self.feedback, 1)
        self.cancel_button = QPushButton('Отмена')
        self.cancel_button.setObjectName('checklistCancel')
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.add_button = QPushButton('Добавить')
        self.add_button.setObjectName('checklistAdd')
        self.add_button.setAutoDefault(False)
        self.add_button.clicked.connect(self._preview_add)
        footer.addWidget(self.add_button)
        body_layout.addLayout(footer)

        shell_layout.addWidget(body, 1)
        outer.addWidget(shell)
        self.entry.textChanged.connect(self._on_text_changed)
        self.entry.returnPressed.connect(self._preview_add)
        self._on_text_changed(self.entry.text())

    def _on_text_changed(self, value: str) -> None:
        self.add_button.setEnabled(can_add(value))
        self.counter.setText(f'{len(value)} симв.')
        self.entry.setToolTip(value)
        self.feedback.setProperty('feedback', 'idle')
        self.feedback.setText('●  ДЕМО · изменения не сохраняются')
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)

    def _preview_add(self) -> None:
        text = self.entry.text()
        if not can_add(text):
            self._set_feedback(status_after_add(text), 'error')
            return
        self.last_preview_value = clean_entry(text)
        self._set_feedback(status_after_add(text), 'success')

    def _set_feedback(self, message: str, status: str) -> None:
        self.feedback.setText('●  ' + message)
        self.feedback.setProperty('feedback', status)
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
