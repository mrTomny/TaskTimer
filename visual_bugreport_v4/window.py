"""Standalone visual Bug Report V4 preview.

No TaskTimer import, persistence, system collection, browser, or network. Pressing
"Подготовить" only renders an in-memory report preview. All strings are DEMO.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QSizePolicy, QTextEdit, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_data import EXAMPLE, SYSTEM, format_issue
from .theme import STYLE

# Exact approved original, already present in the DEV export. Never create a
# substitute 'T' or overwrite the approved branding asset.
MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def label(text: str, role: str | None = None, wrap=False) -> QLabel:
    item = QLabel(text)
    if role:
        item.setObjectName(role)
    item.setWordWrap(wrap)
    if wrap:
        item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return item


def button(text: str, callback, role: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    if role:
        btn.setObjectName(role)
    btn.clicked.connect(callback)
    return btn


class CopperTitleBar(QWidget):
    """Small draggable header, consistent with approved TaskTimer V4 windows."""
    def __init__(self, host: QDialog, caption: str):
        super().__init__(host)
        self.host = host
        self.caption = caption
        self.origin = None
        self.setFixedHeight(52)
        self.x_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть демонстрационное окно')
        self.x_button.setFixedSize(34, 30)

    def resizeEvent(self, event):
        self.x_button.move(self.width() - 43, 10)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        g = QLinearGradient(0, 0, w, 0)
        for stop, color in ((0, '#13141B'), (.61, '#20171A'), (.84, '#98502E'), (1, '#181820')):
            g.setColorAt(stop, QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1, 1, w - 2, 49), 9, 9)
        p.setBrush(QColor(197, 102, 57, 104))
        p.drawPolygon(QPolygonF([
            QPointF(w * .68, 1), QPointF(w * .88, 1),
            QPointF(w * .78, 49), QPointF(w * .60, 49),
        ]))
        p.setPen(QPen(QColor('#ECAC78'), 1))
        p.drawLine(QPointF(w * .76, 1), QPointF(w * .64, 48))
        p.setPen(QPen(QColor('#6B483D'), 1))
        p.drawLine(1, 51, w - 1, 51)
        pix = QPixmap(str(MARK))
        if not pix.isNull():
            p.drawPixmap(13, 8, 34, 34, pix)
        p.setPen(QColor('#F3F1F2'))
        p.setFont(QFont('Segoe UI', 14, QFont.Weight.Bold))
        p.drawText(QRectF(56, 4, max(0, w - 110), 44),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.caption)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self.origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.origin = None
        super().mouseReleaseEvent(event)


class PreviewShell(QDialog):
    def __init__(self, caption: str, size=(820, 600), parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(caption)
        if MARK.is_file():
            self.setWindowIcon(QIcon(str(MARK)))
        self.setStyleSheet(STYLE)
        self.resize(*size)
        self.setMinimumSize(680, 540)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(7, 7, 7, 7)
        outer.setSpacing(0)
        shell = QFrame(self)
        shell.setObjectName('shell')
        stack = QVBoxLayout(shell)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        self.title_bar = CopperTitleBar(self, caption)
        stack.addWidget(self.title_bar)
        inner = QWidget(shell)
        inner.setObjectName('content')
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(14, 13, 14, 13)
        self.body.setSpacing(10)
        stack.addWidget(inner, 1)
        outer.addWidget(shell)


class LocalReportPreview(PreviewShell):
    """A read-only preview, not GitHub, clipboard, or real submission."""
    def __init__(self, report_text: str, parent=None):
        super().__init__('TaskTimer 4.0  |  TOMNY LABS', (755, 580), parent)
        self.setMinimumSize(630, 460)
        h = QHBoxLayout()
        h.addWidget(label('Предпросмотр баг-репорта', 'headline'), 1)
        h.addWidget(label('VISUAL DEMO', 'demoBadge'))
        self.body.addLayout(h)
        self.body.addWidget(label('Это только текстовый предпросмотр. Ничего не отправлено и не скопировано.', 'meta', wrap=True))
        self.report = QPlainTextEdit()
        self.report.setObjectName('report')
        self.report.setReadOnly(True)
        self.report.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.report.setPlainText(report_text)
        self.body.addWidget(self.report, 1)
        footer = QHBoxLayout()
        footer.addWidget(label('GitHub не открывается · сеть не используется', 'hint'), 1)
        footer.addWidget(button('Закрыть', self.accept))
        self.body.addLayout(footer)


class BugReportVisualPreview(PreviewShell):
    """Form deliberately preserves the three legacy content elements."""
    def __init__(self):
        super().__init__('TaskTimer 4.0  |  TOMNY LABS')
        top = QHBoxLayout()
        headings = QVBoxLayout()
        headings.setSpacing(3)
        headings.addWidget(label('Сообщить об ошибке', 'headline'))
        headings.addWidget(label('Описание проблемы и сведения для баг-репорта · локальный визуальный прототип', 'meta'))
        top.addLayout(headings, 1)
        top.addWidget(label('VISUAL DEMO', 'demoBadge'))
        self.body.addLayout(top)

        content = QHBoxLayout()
        content.setSpacing(10)
        left_panel = QFrame()
        left_panel.setObjectName('surface')
        left = QVBoxLayout(left_panel)
        left.setContentsMargins(13, 12, 13, 12)
        left.setSpacing(8)
        left.addWidget(label('ОПИСАНИЕ ПРОБЛЕМЫ', 'section'))
        left.addWidget(label('Что случилось, как повторить ошибку и что ожидалось?', 'meta', wrap=True))
        self.desc_input = QTextEdit()
        self.desc_input.setObjectName('description')
        self.desc_input.setAcceptRichText(False)
        self.desc_input.setPlaceholderText('Например: открыл окно переноса задачи, выбрал дату и нажал «Сохранить»…')
        self.desc_input.setPlainText(EXAMPLE)
        self.desc_input.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        left.addWidget(self.desc_input, 1)
        left_controls = QHBoxLayout()
        left_controls.addWidget(button('Пример', self.put_example))
        left_controls.addWidget(button('Очистить', self.desc_input.clear))
        left_controls.addStretch(1)
        self.symbol_count = label('', 'meta')
        left_controls.addWidget(self.symbol_count)
        left.addLayout(left_controls)
        content.addWidget(left_panel, 7)

        right_panel = QFrame()
        right_panel.setObjectName('side')
        right = QVBoxLayout(right_panel)
        right.setContentsMargins(12, 12, 12, 12)
        right.setSpacing(8)
        right.addWidget(label('ТЕХНИЧЕСКАЯ ИНФОРМАЦИЯ', 'section', wrap=True))
        right.addWidget(label('В обычном TaskTimer эти сведения добавляются автоматически.', 'meta', wrap=True))
        for title, value in (
            ('ВЕРСИЯ', SYSTEM.app_version),
            ('СИСТЕМА', SYSTEM.platform),
            ('АРХИТЕКТУРА', SYSTEM.architecture),
        ):
            card = QFrame()
            card.setObjectName('sysRow')
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(9, 7, 9, 7)
            card_layout.setSpacing(2)
            card_layout.addWidget(label(title, 'meta'))
            card_layout.addWidget(label(value, 'sysValue', wrap=True))
            right.addWidget(card)
        right.addStretch(1)
        right.addWidget(label('В режиме предпросмотра данные вымышленные. Информация о твоём ПК не собирается.', 'safety', wrap=True))
        content.addWidget(right_panel, 4)
        self.body.addLayout(content, 1)

        footnote = label('● VISUAL DEMO · Текст остаётся в этом окне · GitHub и буфер обмена не используются', 'hint', wrap=True)
        self.body.addWidget(footnote)
        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(button('Отмена', self.reject))
        self.prepare_button = button('Подготовить отчёт · ДЕМО', self.show_preview, 'primary')
        footer.addWidget(self.prepare_button)
        self.body.addLayout(footer)
        self.desc_input.textChanged.connect(self.refresh_counter)
        self.refresh_counter()

    def put_example(self):
        self.desc_input.setPlainText(EXAMPLE)

    def refresh_counter(self):
        self.symbol_count.setText(f'{len(self.desc_input.toPlainText())} симв.')
        self.prepare_button.setEnabled(bool(self.desc_input.toPlainText().strip()))

    def show_preview(self):
        if not self.desc_input.toPlainText().strip():
            return
        self.preview = LocalReportPreview(format_issue(self.desc_input.toPlainText()), self)
        self.preview.exec()
