"""Standalone, visual-only rendering of legacy CustomToast.

No imports of TaskTimer services, timers, database or archive. UI interaction
changes only a label in this window. No actual task operations or sound control.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QFontMetrics
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import DeadlineDemoState, DEMO_FEEDBACK
from .theme import STYLE

APPROVED_MARK = (Path(__file__).resolve().parents[1] /
                 'visual_prototype_v4' / 'assets' / 'approved_mark.png')


def named(text: str, name: str) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    return widget


class ElidedDemoLabel(QLabel):
    """Show a tooltip with the complete title when space is limited."""

    def __init__(self, value: str, name: str):
        super().__init__()
        self._complete = value
        self.setObjectName(name)
        self.setToolTip(value)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(value)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.width() > 12:
            metrics = QFontMetrics(self.font())
            self.setText(metrics.elidedText(self._complete, Qt.TextElideMode.ElideRight,
                                            max(1, self.width() - 2)))


class ToastTitleBar(QWidget):
    """Approved V4 titlebar rendering with shared close control."""

    def __init__(self, dialog: QDialog):
        super().__init__(dialog)
        self.dialog = dialog
        self.drag_anchor = None
        self.setFixedHeight(36)
        self._mark = QPixmap(str(APPROVED_MARK))
        self.close_button = V4ChromeCloseButton(
            dialog.reject, parent=self, tooltip='Закрыть демоуведомление')
        self.close_button.setFixedSize(26, 24)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 31, 5)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = max(self.width(), 1)
        gradient = QLinearGradient(0, 0, w, 0)
        for step, color in ((0, '#12151C'), (.58, '#211920'), (.84, '#94542F'), (1, '#171921')):
            gradient.setColorAt(step, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, w - 2, 33), 8, 8)
        painter.setPen(QPen(QColor('#594044'), 1))
        painter.drawLine(QPointF(1, 35), QPointF(w - 1, 35))
        if not self._mark.isNull():
            painter.drawPixmap(7, 5, 26, 26, self._mark)
        painter.setPen(QColor('#F3F1F2'))
        painter.setFont(QFont('Segoe UI', 9, QFont.Weight.DemiBold))
        painter.drawText(QRectF(37, 3, w - 82, 30), Qt.AlignmentFlag.AlignVCenter,
                         'TaskTimer 4.0  |  TOMNY LABS')
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_anchor = (event.globalPosition().toPoint()
                                - self.dialog.frameGeometry().topLeft())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.drag_anchor is not None and
                event.buttons() & Qt.MouseButton.LeftButton):
            self.dialog.move(event.globalPosition().toPoint() - self.drag_anchor)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.drag_anchor = None
        super().mouseReleaseEvent(event)


class DeadlineToastPreview(QDialog):
    """No real deadline notification, no timer, no action dispatch."""

    def __init__(self, state: DeadlineDemoState | None = None):
        super().__init__()
        self.demo_state = state or DeadlineDemoState()
        self.last_demo_action = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Срок задачи истёк · ДЕМО')
        if APPROVED_MARK.is_file():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setFixedSize(430, 260)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('toastShell')
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(ToastTitleBar(self))

        body = QWidget()
        body.setObjectName('toastBody')
        content = QVBoxLayout(body)
        content.setContentsMargins(11, 7, 11, 7)
        content.setSpacing(5)

        heading = QHBoxLayout()
        heading.setSpacing(7)
        heading.addWidget(named('Срок задачи истёк', 'toastTitle'), 1)
        heading.addWidget(named('VISUAL DEMO', 'toastBadge'))
        content.addLayout(heading)
        content.addWidget(named('Напоминание о просроченной задаче', 'toastContext'))

        card = QFrame()
        card.setObjectName('toastTask')
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 6, 10, 6)
        card_layout.setSpacing(2)
        client = ElidedDemoLabel(self.demo_state.client, 'toastClient')
        task = ElidedDemoLabel(self.demo_state.title, 'toastTaskName')
        card_layout.addWidget(client)
        card_layout.addWidget(task)
        deadline_row = QHBoxLayout()
        deadline_row.setSpacing(7)
        deadline_row.addWidget(named(self.demo_state.due, 'toastDeadline'), 1)
        deadline_row.addWidget(named(self.demo_state.lateness, 'toastLate'))
        card_layout.addLayout(deadline_row)
        content.addWidget(card)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.work_button = QPushButton('В работу')
        self.work_button.setObjectName('toastWork')
        self.postpone_button = QPushButton('+1 час')
        self.postpone_button.setObjectName('toastPostpone')
        self.reschedule_button = QPushButton('Перенести')
        self.reschedule_button.setObjectName('toastReschedule')
        for button, action in ((self.work_button, 'work'),
                               (self.postpone_button, 'postpone'),
                               (self.reschedule_button, 'reschedule')):
            button.setAutoDefault(False)
            button.setDefault(False)
            button.clicked.connect(lambda _checked=False, key=action: self.demo_action(key))
            actions.addWidget(button)
        content.addLayout(actions)

        low = QHBoxLayout()
        low.setSpacing(7)
        self.status = named('ДЕМО · действия не изменяют задачи', 'toastStatus')
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        low.addWidget(self.status, 1)
        self.silence_button = QPushButton('Отключить звук')
        self.silence_button.setObjectName('toastSilence')
        self.silence_button.setAutoDefault(False)
        self.silence_button.clicked.connect(lambda: self.demo_action('silence'))
        low.addWidget(self.silence_button)
        content.addLayout(low)

        layout.addWidget(body, 1)
        outer.addWidget(shell)

    def demo_action(self, name: str) -> None:
        if name not in DEMO_FEEDBACK:
            raise ValueError(f'Unknown demo action: {name}')
        self.last_demo_action = name
        self.status.setText(DEMO_FEEDBACK[name])
        self.status.setToolTip(DEMO_FEEDBACK[name])

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
