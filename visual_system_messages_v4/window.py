"""Visual-first preview for info, warning and error dialogs in TaskTimer V4.

The preview never creates real TaskTimer messages, changes tasks, saves data,
opens external links, or performs network calls. The optional clipboard action
copies a synthetic demo error description only after a direct user click.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import KINDS, DemoMessage, copyable_text, make_message
from .theme import STYLE

APPROVED_MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def _label(text: str, name: str, *, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    if wrap:
        widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


class SystemMessageTitleBar(QWidget):
    """Compact draggable V4 title bar with the approved vector close glyph."""

    def __init__(self, host: QDialog):
        super().__init__(host)
        self.host = host
        self._drag_offset = None
        self._mark = QPixmap(str(APPROVED_MARK))
        self.setFixedHeight(40)
        self.close_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть сообщение'
        )
        self.close_button.setFixedSize(28, 27)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 35, 7)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = max(self.width(), 2)
        gradient = QLinearGradient(0, 0, width, 0)
        for point, color in ((0, '#12151C'), (.57, '#211B20'), (.86, '#985D3A'), (1, '#171B23')):
            gradient.setColorAt(point, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, width-2, 37), 9, 9)
        painter.setPen(QPen(QColor('#C38A60'), 1))
        painter.drawLine(QPointF(width * .69, 1), QPointF(width * .61, 37))
        painter.setPen(QPen(QColor('#59433E'), 1))
        painter.drawLine(1, 39, width - 1, 39)
        if not self._mark.isNull():
            painter.drawPixmap(9, 6, 29, 27, self._mark)
        painter.setPen(QColor('#F3F1F2'))
        painter.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        painter.drawText(QRectF(44, 3, width - 84, 32),
                         Qt.AlignmentFlag.AlignVCenter,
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


class SystemMessagesVisualPreview(QDialog):
    """Three synthetic, selectable system message variants in one compact dialog."""

    DEFAULT_WIDTH = 448
    DEFAULT_HEIGHT = 326
    ERROR_HEIGHT = 335
    DETAILS_HEIGHT = 458

    def __init__(self, kind: str = 'info', *, long_text: bool = False):
        super().__init__()
        if kind not in KINDS:
            raise ValueError(f'Invalid visual message kind: {kind}')
        self.long_text = long_text
        self.demo: DemoMessage = make_message(kind, long_text=long_text)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 - Системные сообщения V4 · ДЕМО')
        if APPROVED_MARK.is_file():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setFixedSize(self.DEFAULT_WIDTH, self.DEFAULT_HEIGHT)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)
        shell = QFrame(self)
        shell.setObjectName('systemMessageShell')
        surface = QVBoxLayout(shell)
        surface.setContentsMargins(0, 0, 0, 0)
        surface.setSpacing(0)
        surface.addWidget(SystemMessageTitleBar(self))

        body = QWidget(shell)
        body.setObjectName('systemMessageBody')
        layout = QVBoxLayout(body)
        layout.setContentsMargins(12, 10, 12, 9)
        layout.setSpacing(8)

        header = QHBoxLayout()
        heading_col = QVBoxLayout()
        heading_col.setSpacing(2)
        heading_col.addWidget(_label('Системные сообщения', 'messageHeading'))
        heading_col.addWidget(_label('Единое оформление уведомлений и ошибок', 'messageSubheading'))
        header.addLayout(heading_col, 1)
        header.addWidget(_label('VISUAL DEMO', 'messageBadge'))
        layout.addLayout(header)

        selector = QHBoxLayout()
        selector.setSpacing(5)
        self.tabs = {}
        for item_kind, caption in (("info", "Информация"), ("warning", "Предупреждение"), ("error", "Ошибка")):
            btn = QPushButton(caption)
            btn.setObjectName('messageTab')
            btn.setCheckable(True)
            btn.setAutoDefault(False)
            btn.clicked.connect(lambda checked, selected=item_kind: self.show_kind(selected))
            selector.addWidget(btn)
            self.tabs[item_kind] = btn
        layout.addLayout(selector)

        panel = QFrame()
        panel.setObjectName('messagePanel')
        message_layout = QHBoxLayout(panel)
        message_layout.setContentsMargins(11, 10, 11, 9)
        message_layout.setSpacing(11)
        self.symbol = _label('i', 'messageSymbol')
        self.symbol.setFixedSize(31, 31)
        self.symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_layout.addWidget(self.symbol, 0, Qt.AlignmentFlag.AlignTop)
        msg_col = QVBoxLayout()
        msg_col.setSpacing(5)
        self.title = _label('', 'messageTitle', wrap=True)
        msg_col.addWidget(self.title)
        self.text_scroll = QScrollArea()
        self.text_scroll.setObjectName('messageTextScroll')
        self.text_scroll.setWidgetResizable(True)
        self.text_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.text_scroll.setFixedHeight(71)
        text_host = QWidget()
        text_host.setObjectName('messageTextHost')
        text_layout = QVBoxLayout(text_host)
        text_layout.setContentsMargins(0, 0, 4, 0)
        self.text = _label('', 'messageText', wrap=True)
        self.text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        text_layout.addWidget(self.text)
        text_layout.addStretch(1)
        self.text_scroll.setWidget(text_host)
        msg_col.addWidget(self.text_scroll)
        message_layout.addLayout(msg_col, 1)
        layout.addWidget(panel)

        self.details = QPlainTextEdit()
        self.details.setObjectName('messageDetails')
        self.details.setReadOnly(True)
        self.details.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.details.setFixedHeight(100)
        self.details.hide()
        layout.addWidget(self.details)

        layout.addStretch(1)
        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.status = _label('● ДЕМО · реальные события не вызываются', 'messageStatus')
        footer.addWidget(self.status, 1)
        self.detail_button = QPushButton('Детали')
        self.detail_button.setObjectName('messageDetail')
        self.detail_button.setAutoDefault(False)
        self.detail_button.clicked.connect(self.toggle_details)
        footer.addWidget(self.detail_button)
        self.copy_button = QPushButton('Скопировать')
        self.copy_button.setObjectName('messageCopy')
        self.copy_button.setAutoDefault(False)
        self.copy_button.clicked.connect(self.copy_synthetic_error)
        footer.addWidget(self.copy_button)
        close_button = QPushButton('Закрыть')
        close_button.setObjectName('messageClose')
        close_button.setAutoDefault(False)
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        layout.addLayout(footer)
        surface.addWidget(body, 1)
        outer.addWidget(shell)
        self.show_kind(kind)

    def show_kind(self, kind: str):
        self.demo = make_message(kind, long_text=self.long_text)
        self.title.setText(self.demo.title)
        self.text.setText(self.demo.text)
        self.text.setToolTip(self.demo.text)
        self.symbol.setText(self.demo.symbol)
        self.symbol.setStyleSheet(
            f'QLabel#messageSymbol {{ color: {self.demo.accent}; border-color: {self.demo.accent}; }}'
        )
        self.details.setPlainText(self.demo.details)
        self.details.hide()
        self.detail_button.setText('Детали')
        self.detail_button.setVisible(bool(self.demo.details))
        self.copy_button.setVisible(bool(self.demo.details))
        self.text_scroll.verticalScrollBar().setValue(0)
        for item_kind, button in self.tabs.items():
            button.setChecked(item_kind == kind)
        self._adjust_height()
        self.status.setText('● VISUAL DEMO · без изменений пользовательских данных')

    def _adjust_height(self):
        self.setFixedHeight(self.DETAILS_HEIGHT if self.details.isVisible() else
                            self.ERROR_HEIGHT if self.demo.kind == 'error' else
                            self.DEFAULT_HEIGHT)

    def toggle_details(self):
        if not self.demo.details:
            return
        show = not self.details.isVisible()
        self.details.setVisible(show)
        self.detail_button.setText('Скрыть' if show else 'Детали')
        self._adjust_height()

    def copy_synthetic_error(self):
        if not self.demo.details:
            return
        QApplication.clipboard().setText(copyable_text(self.demo))
        self.status.setText('● ДЕМО · текст ошибки скопирован')

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
