"""Standalone tray menu preview. The real TaskTimer tray and handlers are untouched.

An optional second tray icon exists only while THIS preview window is open.
Both 'restore' and 'quit' merely update a local demo status label. Neither
calls GuildDashboard, QCoreApplication.quit, TaskTimer services or the DB.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QMenu,
    QPushButton, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import build_actions, demo_response
from .theme import WINDOW_STYLE, TRAY_MENU_STYLE

DEV_ROOT = Path(__file__).resolve().parents[1]
APPROVED_MARK = DEV_ROOT / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'
APPROVED_ICO = DEV_ROOT / 'unified_v4' / 'assets' / 'TaskTimer4.ico'


class TrayPreviewTitleBar(QWidget):
    def __init__(self, host: QDialog):
        super().__init__(host)
        self.host = host
        self._offset = None
        self._mark = QPixmap(str(APPROVED_MARK))
        self.setFixedHeight(39)
        self.close_button = V4ChromeCloseButton(host.reject, parent=self)
        self.close_button.setFixedSize(28, 28)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 35, 6)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = max(self.width(), 2)
        gradient = QLinearGradient(0, 0, width, 0)
        for stop, color in ((0, '#12151C'), (.56, '#211B20'), (.85, '#975B38'), (1, '#171B23')):
            gradient.setColorAt(stop, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, width - 2, 36), 8, 8)
        painter.setPen(QPen(QColor('#BE8861'), 1))
        painter.drawLine(QPointF(width * .68, 1), QPointF(width * .60, 36))
        painter.setPen(QPen(QColor('#5A4240'), 1))
        painter.drawLine(1, 38, width - 1, 38)
        if not self._mark.isNull():
            painter.drawPixmap(8, 5, 28, 28, self._mark)
        painter.setFont(QFont('Segoe UI', 9, QFont.Weight.Bold))
        painter.setPen(QColor('#F3F0F1'))
        painter.drawText(QRectF(42, 3, width - 85, 31),
                         Qt.AlignmentFlag.AlignVCenter,
                         'TaskTimer 4.0  |  TOMNY LABS')
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._offset = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self._offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._offset = None
        super().mouseReleaseEvent(event)


class TrayMenuVisualPreview(QDialog):
    """Small preview plus the actual QMenu styling for visual acceptance."""

    def __init__(self, *, show_tray: bool = True):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Меню трея · VISUAL DEMO')
        self.setFixedSize(398, 259)
        self.setStyleSheet(WINDOW_STYLE)
        self.tray_icon = None
        self.show_tray_on_start = show_tray
        self.icon = QIcon(str(APPROVED_ICO))
        if self.icon.isNull():
            self.icon = QIcon(str(APPROVED_MARK))
        self.setWindowIcon(self.icon)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)
        shell = QFrame(self)
        shell.setObjectName('trayPreviewShell')
        surface = QVBoxLayout(shell)
        surface.setSpacing(0)
        surface.setContentsMargins(0, 0, 0, 0)
        surface.addWidget(TrayPreviewTitleBar(self))

        body = QWidget()
        body.setObjectName('trayPreviewBody')
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 9, 12, 8)
        layout.setSpacing(7)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel('Меню системного трея')
        title.setObjectName('trayHeading')
        titles.addWidget(title)
        subtitle = QLabel('Две привычные команды · новое оформление')
        subtitle.setObjectName('traySubheading')
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        demo = QLabel('VISUAL DEMO')
        demo.setObjectName('trayBadge')
        header.addWidget(demo)
        layout.addLayout(header)

        card = QFrame()
        card.setObjectName('trayCard')
        card_lay = QHBoxLayout(card)
        card_lay.setContentsMargins(11, 10, 11, 10)
        mark = QLabel()
        mark.setFixedSize(35, 35)
        mark.setPixmap(QPixmap(str(APPROVED_MARK)).scaled(30, 30,
                       Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation))
        card_lay.addWidget(mark)
        app_info = QVBoxLayout()
        app_info.setSpacing(3)
        name = QLabel('TaskTimer 4.0')
        name.setObjectName('trayApp')
        app_info.addWidget(name)
        sub = QLabel('Тестовый значок и контекстное меню')
        sub.setObjectName('trayMeta')
        app_info.addWidget(sub)
        card_lay.addLayout(app_info, 1)
        layout.addWidget(card)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.preview_button = QPushButton('Открыть меню')
        self.preview_button.setObjectName('trayShowMenu')
        self.preview_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.preview_button.clicked.connect(self.open_menu)
        row.addWidget(self.preview_button)
        self.toggle_button = QPushButton('Значок в трее')
        self.toggle_button.setObjectName('trayToggleIcon')
        self.toggle_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_button.clicked.connect(self.toggle_tray)
        row.addWidget(self.toggle_button)
        layout.addLayout(row)

        self.status = QLabel('● Выбор команды не влияет на работающий TaskTimer.')
        self.status.setObjectName('trayStatus')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch(1)
        surface.addWidget(body, 1)
        outer.addWidget(shell)

        self.menu = QMenu(self)
        self.menu.setObjectName('trayV4Menu')
        self.menu.setStyleSheet(TRAY_MENU_STYLE)
        self.menu.setMinimumWidth(242)
        for item in build_actions():
            action = self.menu.addAction(item.title)
            action.triggered.connect(lambda checked=False, code=item.code: self.select_demo_action(code))

        if self.show_tray_on_start:
            self.create_demo_tray()
        self._sync_toggle_button()

    def create_demo_tray(self):
        if self.tray_icon is not None:
            return
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.status.setText('● Трей Windows недоступен. Используй кнопку «Открыть меню».')
            return
        icon = QSystemTrayIcon(self.icon, self)
        icon.setToolTip('TaskTimer 4.0 - VISUAL DEMO (без настоящих действий)')
        icon.setContextMenu(self.menu)
        icon.activated.connect(self._tray_activated)
        icon.show()
        self.tray_icon = icon
        self.status.setText('● ДЕМО-значок активен. Нажми его правой кнопкой мыши.')

    def toggle_tray(self):
        if self.tray_icon is None:
            self.create_demo_tray()
        else:
            self.tray_icon.hide()
            self.tray_icon.setContextMenu(None)
            self.tray_icon.deleteLater()
            self.tray_icon = None
            self.status.setText('● ДЕМО-значок скрыт; меню доступно через кнопку.')
        self._sync_toggle_button()

    def _sync_toggle_button(self):
        self.toggle_button.setText('Убрать значок' if self.tray_icon else 'Значок в трее')

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.status.setText('● ДЕМО: двойной щелчок активировал только предпросмотр.')

    def select_demo_action(self, code: str):
        self.status.setText('● ' + demo_response(code))

    def open_menu(self):
        pos = self.preview_button.mapToGlobal(self.preview_button.rect().bottomLeft())
        self.menu.popup(pos)

    def _remove_demo_tray(self):
        if self.tray_icon is not None:
            self.tray_icon.hide()
            self.tray_icon.setContextMenu(None)
            self.tray_icon = None

    def done(self, result):
        # QDialog.reject() may bypass closeEvent; ensure the temporary tray
        # icon disappears for Escape, X, Alt+F4 and explicit close alike.
        self._remove_demo_tray()
        super().done(result)

    def closeEvent(self, event):
        self._remove_demo_tray()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
