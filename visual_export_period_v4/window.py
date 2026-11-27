"""Standalone Date Range visual prototype, never writes files or accesses TaskTimer data."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from PyQt6.QtCore import Qt, QPointF, QRectF, QDate
from PyQt6.QtGui import QIcon, QPainter, QPen, QPixmap, QColor, QFont, QLinearGradient
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
    QWidget, QDateEdit, QSizePolicy,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import PreviewRange, recent_month
from .theme import THEME

MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def text(value: str, role: str) -> QLabel:
    widget = QLabel(value)
    widget.setObjectName(role)
    return widget


class TitleBar(QWidget):
    """Small movable header using the existing, approved TOMNY Labs icon."""
    def __init__(self, parent: QDialog):
        super().__init__(parent)
        self.host = parent
        self.offset = None
        self.setFixedHeight(42)
        self.close_button = V4ChromeCloseButton(
            parent.reject, parent=self, tooltip='Закрыть визуальный прототип')
        self.close_button.setFixedSize(29, 27)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 34, 7)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = max(1, self.width())
        g = QLinearGradient(0, 0, w, 0)
        for f, color in ((0, '#12151C'), (.60, '#1F1A20'), (.85, '#92512F'), (1, '#1A1C24')):
            g.setColorAt(f, QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1, 1, w - 2, 39), 9, 9)
        p.setPen(QPen(QColor('#BD7950'), 1))
        p.drawLine(QPointF(w * .69, 1), QPointF(w * .62, 39))
        p.setPen(QPen(QColor('#543F3C'), 1))
        p.drawLine(1, 41, w - 1, 41)
        mark = QPixmap(str(MARK))
        if not mark.isNull():
            p.drawPixmap(9, 5, 32, 32, mark)
        p.setFont(QFont('Segoe UI', 11, QFont.Weight.Bold))
        p.setPen(QColor('#F3F1F2'))
        p.drawText(QRectF(45, 2, w - 91, 37), Qt.AlignmentFlag.AlignVCenter,
                   'TaskTimer 4.0  |  TOMNY LABS')
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.offset = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self.offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.offset = None
        super().mouseReleaseEvent(event)


class ExportPeriodVisualPreview(QDialog):
    """Visual demo of legacy DateRangeDialog; exporting is intentionally unavailable."""
    def __init__(self, today: date | None = None):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Выбор периода выгрузки')
        if MARK.is_file():
            self.setWindowIcon(QIcon(str(MARK)))
        self.setStyleSheet(THEME)
        self.setFixedSize(430, 295)
        initial = recent_month(today or date.today())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('exportShell')
        stack = QVBoxLayout(shell)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        stack.addWidget(TitleBar(self))
        body = QWidget()
        body.setObjectName('exportBody')
        content = QVBoxLayout(body)
        content.setContentsMargins(13, 11, 13, 10)
        content.setSpacing(8)

        heading = QHBoxLayout()
        heading.addWidget(text('Выбор периода выгрузки', 'exportHeading'), 1)
        heading.addWidget(text('VISUAL DEMO', 'exportDemo'))
        content.addLayout(heading)
        content.addWidget(text('Укажи даты начала и окончания · файлы не создаются', 'exportMeta'))

        date_surface = QFrame()
        date_surface.setObjectName('exportDates')
        date_row = QHBoxLayout(date_surface)
        date_row.setContentsMargins(9, 9, 9, 9)
        date_row.setSpacing(8)
        self.start_date = self._date_card('С', initial.start, date_row)
        self.end_date = self._date_card('ПО', initial.end, date_row)
        content.addWidget(date_surface)

        self.summary = text('', 'exportSummary')
        self.summary.setMinimumHeight(18)
        content.addWidget(self.summary)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addWidget(text('● ДЕМО · выгрузка отключена', 'exportFoot'), 1)
        self.cancel_button = QPushButton('Отмена')
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.export_button = QPushButton('Выгрузить · ДЕМО')
        self.export_button.setObjectName('exportPrimary')
        self.export_button.clicked.connect(self.show_selection)
        footer.addWidget(self.export_button)
        content.addLayout(footer)
        stack.addWidget(body)
        outer.addWidget(shell)
        self.start_date.dateChanged.connect(self._on_changed)
        self.end_date.dateChanged.connect(self._on_changed)
        self._on_changed()

    @staticmethod
    def _date_card(caption: str, value: date, row: QHBoxLayout) -> QDateEdit:
        card = QFrame()
        card.setObjectName('exportDateCard')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 7, 8, 7)
        layout.setSpacing(5)
        layout.addWidget(text(caption, 'exportFieldLabel'))
        editor = QDateEdit()
        editor.setObjectName('exportDate')
        editor.setCalendarPopup(True)
        editor.setDisplayFormat('dd.MM.yyyy')
        editor.setDate(QDate(value.year, value.month, value.day))
        editor.setMinimumHeight(35)
        editor.setMinimumWidth(166)
        editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        editor.setToolTip('Можно ввести дату с клавиатуры или выбрать в календаре')
        layout.addWidget(editor)
        row.addWidget(card, 1)
        return editor

    def selected_range(self) -> PreviewRange:
        a, b = self.start_date.date(), self.end_date.date()
        return PreviewRange(date(a.year(), a.month(), a.day()), date(b.year(), b.month(), b.day()))

    def _on_changed(self):
        period = self.selected_range()
        if not period.valid:
            self.summary.setText('Дата начала не должна быть позже даты окончания')
            self.summary.setObjectName('exportSummaryError')
            self.export_button.setEnabled(False)
        else:
            self.summary.setText(f'{period.caption} · {period.days} дн.')
            self.summary.setObjectName('exportSummary')
            self.export_button.setEnabled(True)
        self.summary.style().unpolish(self.summary)
        self.summary.style().polish(self.summary)

    def show_selection(self):
        """Only shows a confirmation in this window; never writes or exports."""
        period = self.selected_range()
        if period.valid:
            self.summary.setText(f'ДЕМО: выбран период {period.caption} · файл не создан')
