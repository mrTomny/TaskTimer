"""Standalone visual-only replacement for two legacy QMessageBox confirmations.

No connection to TaskTimer events, repositories, settings, timers or services.
Buttons only update status text within this preview window.
"""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QIcon, QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import ConfirmationState, MODE_COMPLETE, demo_feedback, make_state
from .theme import STYLE

APPROVED_MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'

def _label(text: str, name: str, *, wrap: bool = False) -> QLabel:
    item = QLabel(text)
    item.setObjectName(name)
    item.setWordWrap(wrap)
    return item

class ConfirmTitleBar(QWidget):
    def __init__(self, host: QDialog):
        super().__init__(host)
        self.host = host
        self._drag_offset = None
        self._mark = QPixmap(str(APPROVED_MARK))
        self.setFixedHeight(38)
        self.close_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть окно подтверждения'
        )
        self.close_button.setFixedSize(27, 25)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 32, 6)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = max(self.width(), 2)
        gradient = QLinearGradient(0, 0, width, 0)
        for point, color in ((0, '#12151C'), (.57, '#211B20'), (.86, '#965A38'), (1, '#171B23')):
            gradient.setColorAt(point, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, width - 2, 35), 9, 9)
        painter.setPen(QPen(QColor('#C38A60'), 1))
        painter.drawLine(QPointF(width * .70, 1), QPointF(width * .63, 35))
        painter.setPen(QPen(QColor('#58423F'), 1))
        painter.drawLine(1, 37, width - 1, 37)
        if not self._mark.isNull():
            painter.drawPixmap(9, 5, 28, 28, self._mark)
        painter.setPen(QColor('#F3F1F2'))
        painter.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        painter.drawText(QRectF(42, 3, width - 80, 32), Qt.AlignmentFlag.AlignVCenter,
                         'TaskTimer 4.0  |  TOMNY LABS')
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

class TaskConfirmationPreview(QDialog):
    """Compact visual preview. Does not confirm or modify any real task."""
    def __init__(self, state: ConfirmationState | None = None):
        super().__init__()
        self.demo = state or make_state()
        self.last_choice: str | None = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Подтверждение действия · ДЕМО')
        if APPROVED_MARK.is_file():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setFixedWidth(432)
        self.setFixedHeight(
            (304 if self.demo.mode == MODE_COMPLETE else 290)
            if len(self.demo.task_title) > 75 else
            (279 if self.demo.mode == MODE_COMPLETE else 266)
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('taskConfirmShell')
        surface = QVBoxLayout(shell)
        surface.setContentsMargins(0, 0, 0, 0)
        surface.setSpacing(0)
        surface.addWidget(ConfirmTitleBar(self))

        body = QWidget()
        body.setObjectName('taskConfirmBody')
        layout = QVBoxLayout(body)
        layout.setContentsMargins(11, 8, 11, 7)
        layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(_label(self.demo.heading, 'taskConfirmHeading'), 1)
        top.addWidget(_label('VISUAL DEMO', 'taskConfirmBadge'))
        layout.addLayout(top)

        info = QFrame()
        info.setObjectName('taskConfirmInfo')
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(10, 7, 10, 7)
        info_layout.setSpacing(2)
        self.question_label = _label(self.demo.question, 'taskConfirmQuestion', wrap=True)
        info_layout.addWidget(self.question_label)
        task_line = _label(self.demo.task_title, 'taskConfirmTask', wrap=True)
        task_line.setMaximumHeight(56 if len(self.demo.task_title) > 75 else 39)
        task_line.setToolTip(self.demo.task_title)
        info_layout.addWidget(task_line)
        info_layout.addWidget(_label(self.demo.client, 'taskConfirmClient'))
        layout.addWidget(info)

        notice = QFrame()
        notice.setObjectName('taskConfirmNotice')
        notice_layout = QVBoxLayout(notice)
        notice_layout.setContentsMargins(10, 5, 10, 5)
        notice_layout.addWidget(_label(self.demo.explanation, 'taskConfirmExplain', wrap=True))
        layout.addWidget(notice)

        layout.addStretch(1)
        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.cancel_button = QPushButton('Отмена')
        self.cancel_button.setObjectName('taskConfirmCancel')
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(lambda: self._choose('cancel'))
        self.confirm_button = QPushButton(self.demo.primary_label)
        self.confirm_button.setObjectName('taskConfirmConfirm')
        self.confirm_button.setAutoDefault(False)
        self.confirm_button.clicked.connect(lambda: self._choose('confirm'))
        footer.addStretch(1)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.confirm_button)
        layout.addLayout(footer)

        self.status = _label('●  ДЕМО · реальные действия отключены', 'taskConfirmStatus')
        self.status.setToolTip('Никакие задачи или данные не изменяются')
        layout.addWidget(self.status)
        surface.addWidget(body, 1)
        outer.addWidget(shell)

    def _choose(self, choice: str) -> None:
        self.last_choice = choice
        self.status.setText(demo_feedback(choice))
        self.status.setToolTip(self.status.text())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
