"""Standalone visual mock of the legacy TaskTimer exit-choice QMessageBox.

All buttons update only local labels. Does not access TaskTimer services, tray,
files, DB, settings, timers, backups, network, clipboard, or OS shutdown.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QFont
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import DEMO_CHOICES, ExitDemoState
from .theme import STYLE

APPROVED_MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def label(value: str, name: str, *, wrap: bool = False) -> QLabel:
    result = QLabel(value)
    result.setObjectName(name)
    result.setWordWrap(wrap)
    return result


class ExitTitleBar(QWidget):
    """Compact sibling of the approved V4 header, shared chrome close button."""

    def __init__(self, host: QDialog):
        super().__init__(host)
        self.host = host
        self._drag = None
        self.setFixedHeight(38)
        self.close_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть окно предпросмотра'
        )
        self.close_button.setFixedSize(27, 25)
        self._mark = QPixmap(str(APPROVED_MARK))

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 32, 6)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = max(self.width(), 1)
        g = QLinearGradient(0, 0, w, 0)
        for point, color in ((0.0, '#12151C'), (.58, '#201A20'), (.85, '#955530'), (1.0, '#191B22')):
            g.setColorAt(point, QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1, 1, w - 2, 35), 9, 9)
        p.setPen(QPen(QColor('#BD7950'), 1))
        p.drawLine(QPointF(w * .69, 1), QPointF(w * .62, 35))
        p.setPen(QPen(QColor('#56403E'), 1))
        p.drawLine(1, 37, w - 1, 37)
        if not self._mark.isNull():
            p.drawPixmap(9, 5, 28, 28, self._mark)
        p.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        p.setPen(QColor('#F3F1F2'))
        p.drawText(QRectF(42, 3, w - 82, 32), Qt.AlignmentFlag.AlignVCenter,
                   'TaskTimer 4.0  |  TOMNY LABS')
        p.end()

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


class ExitVisualPreview(QDialog):
    """Visual demo of the three options from TaskTimer.closeEvent (no app actions)."""

    def __init__(self, state: ExitDemoState | None = None):
        super().__init__()
        self.demo = state or ExitDemoState()
        self.last_choice: str | None = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Закрытие приложения · ДЕМО')
        if APPROVED_MARK.is_file():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setFixedWidth(424)
        self.setFixedHeight(276 if self.demo.show_task_warning else 242)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('exitShell')
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(ExitTitleBar(self))

        body = QWidget()
        body.setObjectName('exitContent')
        content = QVBoxLayout(body)
        content.setContentsMargins(12, 8, 12, 8)
        content.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        head.addWidget(label('Закрытие TaskTimer', 'exitHeading'), 1)
        head.addWidget(label('VISUAL DEMO', 'exitDemoBadge'))
        content.addLayout(head)
        # Repeated explanatory line removed to keep this helper dialog compact.

        decision = QFrame()
        decision.setObjectName('exitDecision')
        decision_box = QVBoxLayout(decision)
        decision_box.setContentsMargins(10, 7, 10, 7)
        decision_box.setSpacing(3)
        decision_box.addWidget(label('Продолжить работу в фоне или выйти?', 'exitSection'))
        decision_box.addWidget(label(
            ('В трее таймеры и напоминания продолжают работать.'
             if self.demo.tray_available else 'Сворачивание в трей сейчас недоступно.'),
            'exitInfoText', wrap=True))
        content.addWidget(decision)

        if self.demo.show_task_warning:
            warning = QFrame()
            warning.setObjectName('exitWarning')
            warning_box = QVBoxLayout(warning)
            warning_box.setContentsMargins(10, 6, 10, 6)
            warning_box.setSpacing(2)
            warning_box.addWidget(label('!  Есть незавершённые задачи', 'exitWarningHead'))
            warning_box.addWidget(label(self.demo.task_hint, 'exitWarningBody', wrap=True))
            content.addWidget(warning)
        else:
            info = QFrame()
            info.setObjectName('exitInfo')
            info_box = QHBoxLayout(info)
            info_box.setContentsMargins(9, 4, 9, 4)
            info_box.addWidget(label('●  Предупреждений для этого демосостояния нет', 'exitInfoText'))
            content.addWidget(info)

        content.addStretch(1)
        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.tray_button = QPushButton('Свернуть в трей')
        self.tray_button.setObjectName('exitTray')
        self.tray_button.setMinimumWidth(120)
        self.tray_button.setEnabled(self.demo.tray_available)
        self.tray_button.setToolTip('ДЕМО: не сворачивает настоящую программу')
        self.tray_button.clicked.connect(lambda: self.choose('tray'))
        footer.addWidget(self.tray_button)
        footer.addStretch(1)
        self.cancel_button = QPushButton('Отмена')
        self.cancel_button.setObjectName('exitCancel')
        self.cancel_button.clicked.connect(lambda: self.choose('cancel'))
        footer.addWidget(self.cancel_button)
        self.quit_button = QPushButton('Закрыть полностью')
        self.quit_button.setObjectName('exitQuit')
        self.quit_button.setMinimumWidth(126)
        self.quit_button.clicked.connect(lambda: self.choose('quit'))
        footer.addWidget(self.quit_button)
        content.addLayout(footer)

        self.status = label('●  ДЕМО · реальные действия отключены', 'exitStatus')
        self.status.setMinimumHeight(16)
        self.status.setToolTip('Любая кнопка показывает только местное демосообщение')
        content.addWidget(self.status)

        layout.addWidget(body, 1)
        outer.addWidget(shell)
        self.cancel_button.setAutoDefault(False)
        self.quit_button.setAutoDefault(False)
        self.tray_button.setAutoDefault(False)

    def choose(self, action: str):
        """Update this widget only. Never hide, minimize or terminate TaskTimer."""
        if action == 'tray' and not self.demo.tray_available:
            return
        if action not in DEMO_CHOICES:
            raise ValueError(f'Unknown demo choice: {action}')
        self.last_choice = action
        self.status.setText(DEMO_CHOICES[action])
        self.status.setToolTip(DEMO_CHOICES[action])

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
