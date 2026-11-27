"""Approved Analytics V4 UI populated from real TEST TaskRepository facts.

Standalone visual_analytics_v4 keeps its immutable visual demo data; this
subclass changes the embedded view ONLY. No writes, no additional DB instance.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text
from datetime import timedelta
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont
from PyQt6.QtWidgets import QLabel, QWidget, QFrame
from tabs.events import events
from visual_analytics_v4.window import AnalyticsV4Window
from visual_analytics_v4.demo_data import PERIODS, format_duration, date_caption
from visual_analytics_v4.widgets import HeatmapCanvas, DonutCanvas, ClientBars
from visual_analytics_v4.theme import D
from .analytics_live_access import load_test_analytics_snapshot


class LiveHeatmapCanvas(HeatmapCanvas):
    """Place dates below the correct weekday, unlike sequential demo tiles."""

    def paintEvent(self, event):
        QWidget.paintEvent(self, event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._hit = []
        rows = tuple(self.rows[-35:])
        if not rows:
            painter.end()
            return
        first_monday = rows[0].day - timedelta(days=rows[0].day.weekday())
        weeks = max(1, ((rows[-1].day - first_monday).days // 7) + 1)
        left, top, gap = 28, 21, 5
        width = max(9, (self.width() - left - 10 - 6 * gap) / 7)
        height = max(9, (self.height() - top - 7 - (weeks - 1) * gap) / weeks)
        for i, short in enumerate(('ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС')):
            painter.setPen(QColor(D.subtle))
            painter.drawText(QRectF(left + i * (width + gap), 1, width, 15), Qt.AlignmentFlag.AlignHCenter, short)
        maximum = max(1, max(day.minutes for day in rows))
        for entry in rows:
            idx = (entry.day - first_monday).days
            row, col = divmod(idx, 7)
            rect = QRectF(left + col * (width + gap), top + row * (height + gap), width, height)
            self._hit.append((rect, entry))
            amount = entry.minutes / maximum
            color = '#30333C' if entry.minutes == 0 else '#6F4435' if amount < .35 else '#A86A46' if amount < .7 else '#EBA36D'
            painter.setBrush(QColor(color))
            painter.setPen(QPen(QColor('#4C4244'), .7))
            painter.drawRoundedRect(rect, 4, 4)
            if width >= 25 and height >= 17:
                font = painter.font()
                font.setPixelSize(10)
                painter.setFont(font)
                painter.setPen(QColor('#FFEDDA') if entry.minutes else QColor(D.subtle))
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(entry.day.day))
        painter.end()


class LiveDonutCanvas(DonutCanvas):
    """Zero unique tasks must show zero, not demo widget's max(1,total)."""
    def paintEvent(self, event):
        if sum(self.distribution.values()) > 0:
            return super().paintEvent(event)
        QWidget.paintEvent(self, event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = max(60, min(self.height() - 6, self.width() * .43, 154))
        rect = QRectF(8, (self.height() - size) / 2, size, size)
        painter.setPen(QPen(QColor('#42414D'), 12))
        painter.drawArc(rect.adjusted(8, 8, -8, -8), 0, 360 * 16)
        painter.setPen(QColor(D.text))
        font = painter.font()
        font.setPixelSize(22)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect.adjusted(0, 0, 0, -6), Qt.AlignmentFlag.AlignCenter, '0')
        font.setPixelSize(10)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(D.dim))
        painter.drawText(rect.adjusted(0, 31, 0, 0), Qt.AlignmentFlag.AlignCenter, 'задач')
        painter.end()


class LiveClientBars(ClientBars):
    """An empty client set is genuinely empty, never a fabricated category."""
    def paintEvent(self, event):
        if self.clients:
            return super().paintEvent(event)
        QWidget.paintEvent(self, event)
        painter = QPainter(self)
        painter.setPen(QColor(D.dim))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Нет учтённого времени по клиентам')
        painter.end()


class AnalyticsLiveV4(AnalyticsV4Window):
    """Only the embedded Unified V4 analytics screen reads the TEST profile."""
    def __init__(self, task_repo, main_win):
        self._live_ready = False
        self._task_repo = task_repo
        self._main_win = main_win
        super().__init__('compact')
        self._live_ready = True
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Аналитика · TEST MODE'))
        self._replace_widget('heatmap', LiveHeatmapCanvas())
        self._replace_widget('donut', LiveDonutCanvas())
        self._replace_widget('client_bars', LiveClientBars())
        for label in self.findChildren(QLabel):
            value = label.text()
            if value == 'ОБЗОР РЕЗУЛЬТАТОВ   /   VISUAL FIRST':
                label.setText(ui_text('ОБЗОР РЕЗУЛЬТАТОВ / TEST MODE'))
            elif value == 'VISUAL DEMO · показатели не связаны с данными TaskTimer':
                self.live_footer = label
                label.setText(ui_text('TEST MODE · учёт по датам истории · только чтение'))
            elif value == 'демонстрационный набор':
                label.setText('текущие статусы · все задачи')
        # The demo constructor has its own selected day; the first real refresh
        # happens only after the TEST profile is validated.
        self.refresh_live_data()
        events.data_changed.connect(self._changed)

    def _replace_widget(self, name, replacement):
        original = getattr(self, name)
        parent = original.parentWidget()
        layout = parent.layout()
        if layout is None or layout.replaceWidget(original, replacement) is None:
            raise RuntimeError(f'Analytics layout missing widget: {name}')
        setattr(self, name, replacement)
        original.hide()
        original.deleteLater()

    def _changed(self):
        if self.isVisible():
            self.refresh_live_data()

    def refresh_live_data(self):
        self._refresh()

    def _refresh(self):
        if not getattr(self, '_live_ready', False):
            return super()._refresh()
        report = load_test_analytics_snapshot(self._main_win, self._task_repo, self.period)
        # Assign UI state only after the gated TEST read and projection finish.
        self.kpi_time.set_metric(format_duration(report.total_minutes), 'ч : мин')
        self.kpi_time.setToolTip('Датированное время по истории и текущему запуску. Остаток без даты не включён.')
        self.kpi_done.set_metric(str(report.completed), f'закрыто {report.closed}')
        self.kpi_done.setToolTip('Завершённые этапы по дате журнала; отдельно закрытые задачи, включая отменённые.')
        self.kpi_active.set_metric(f'{report.active_days}/{report.period}', 'с активностью')
        self.kpi_sessions.set_metric(str(report.sessions), 'пусков по журналу')
        self.trend.set_rows(report.daily)
        self.heatmap.set_rows(report.daily)
        self.donut.distribution = report.distribution
        self.donut.update()
        self.client_bars.clients = report.clients[:4]
        self.client_bars.update()
        first, last = report.daily[0].day, report.daily[-1].day
        self.date_range.setText(ui_text(f'{first:%d.%m.%Y} — {last:%d.%m.%Y} · тестовая база'))
        if report.peak_day is not None:
            self.peak.setText(f'Пик: {date_caption(report.peak_day)} · {format_duration(report.peak_minutes)}')
        else:
            self.peak.setText('Пик: записей времени нет')
        self.summary.setText(
            f'Среднее за активный день: {format_duration(report.average_minutes)}. '
            f'Без дат: {format_duration(report.undated_seconds // 60)}'
        )
        self.summary.setToolTip(
            'Время в истории относится к дате записи, а не обязательно к дню фактической работы. '
            'Без дат — накопленный счётчик time_spent; распределять его по дням без журнала нельзя. '
            'Даты создания задач в базе нет; показатель созданных задач не рассчитывается.'
        )
        if hasattr(self, 'live_footer'):
            self.live_footer.setText(ui_text('TEST MODE · время по журналу; без дат: ') + format_duration(report.undated_seconds // 60))
            self.live_footer.setToolTip(self.summary.toolTip())
        for value, button in self.period_buttons.items():
            button.setObjectName('active' if value == self.period else 'inactive')
            button.style().unpolish(button)
            button.style().polish(button)
        if report.daily:
            self.set_selected_day(report.daily[-1])
