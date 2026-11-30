"""Approved Calendar V4 appearance with TEST-profile TaskRepository data.

Standalone visual_calendar_v4 preview remains strictly DEMO-only.
This widget reads the existing repository and never alters tasks or the DB.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text

from datetime import date

from PyQt6.QtCore import Qt, QEvent, pyqtSignal
from PyQt6.QtWidgets import QLabel, QFrame, QPushButton

from tabs.events import events
from tabs import time_service
from visual_calendar_v4.demo_data import month_title, select_events
from visual_calendar_v4.window import CalendarV4Window
from visual_calendar_v4.theme import P
from .calendar_live_access import load_test_calendar_events



class CalendarLiveV4(CalendarV4Window):
    """Only the embedded Unified V4 calendar; never modifies the preview."""

    task_requested = pyqtSignal(str)

    def __init__(self, task_repo, main_win):
        self._live_ready = False
        self.live_events = ()
        self._task_repo = task_repo
        self._main_win = main_win
        super().__init__('compact')
        self._live_ready = True
        self.month = self.selected = time_service.now(getattr(self._main_win,'tz_offset',3)).date()
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Календарь · TEST MODE'))
        for title in self.hero.findChildren(QLabel):
            if title.text() == 'ПЛАНИРОВАНИЕ  /  VISUAL FIRST':
                title.setText(ui_text('ПЛАНИРОВАНИЕ / TEST MODE'))
        for title in self.bottom.findChildren(QLabel):
            if title.text() == 'Сроки и задачи показаны на демонстрационных данных':
                title.setText(ui_text('Реальные задачи тестового профиля · только чтение'))
            elif title.text() == 'TASKTIMER 4.0  ·  VISUAL DEMO':
                title.setText(ui_text('TASKTIMER 4.0 · TEST MODE'))
        for btn in self.hero.findChildren(QPushButton):
            if btn.text() == 'Сегодня':
                btn.setToolTip('Перейти к сегодняшней дате')
        self._render()
        # Host event bus, not a new timer. Hidden calendar refreshes on next entry.
        events.data_changed.connect(self._changed)

    def _changed(self):
        if self.isVisible():
            self.refresh_live_data()

    def refresh_live_data(self, *, return_to_today=False):
        # Read and validate the TEST profile before changing visible state.
        new_events = tuple(load_test_calendar_events(self._main_win, self._task_repo))
        if return_to_today:
            self._restore_current_month()
        self.live_events = new_events
        self._render()

    def _restore_current_month(self):
        """Reset the embedded calendar on entry and when Today is clicked.

        Do not clear search/status filters: only the browsed date and view
        are reset.  Repository refreshes from the event bus retain the
        user's current position while the calendar is already open.
        """
        self.selected = self.month = time_service.now(getattr(self._main_win,'tz_offset',3)).date()
        if self.mode != 'Месяц':
            self.mode = 'Месяц'
            for key, btn in self.mode_buttons.items():
                btn.setObjectName('tabOn' if key == self.mode else 'tabOff')
                btn.style().unpolish(btn)
                btn.style().polish(btn)

    def go_today(self):
        if not getattr(self, '_live_ready', False):
            return super().go_today()
        self._restore_current_month()
        self._render()

    def _render(self, *args):
        if not getattr(self, '_live_ready', False):
            return super()._render(*args)
        self.month_heading.setText(month_title(self.month))
        visible = select_events(self.live_events, search=self.search.text())
        if self.state == 'active':
            visible = [e for e in visible if e.raw_status == 'В работе' and not e.archived]
        elif self.state == 'complete':
            visible = [e for e in visible if e.state == 'complete']
        month_items = [item for item in visible if
                       (item.day.year, item.day.month) == (self.month.year, self.month.month)]
        self._update_metric(self.metric_total, str(len(month_items)), 'задач и этапов по датам', P.copper)
        self._update_metric(self.metric_active,
                            str(sum(item.raw_status == 'В работе' and not item.archived for item in month_items)),
                            'сейчас в работе', P.blue)
        self._update_metric(self.metric_due,
                            str(sum(item.state == 'due' for item in month_items)),
                            'просроченные сроки', P.red)
        self._update_metric(self.metric_done,
                            str(sum(item.state == 'complete' for item in month_items)),
                            'выполненные этапы', P.green)
        self.calendar.render(self.mode, self.month, self.selected, visible)
        self.calendar.count.setText(ui_text(f'{len(month_items)} записей · TEST'))
        self.detail.render(self.selected, visible)
        day_events = select_events(visible, day=self.selected)
        self.detail.subtitle.setText(ui_text(f'{len(day_events)} записей · тестовая база'))
        attention = sum(e.state in ('active', 'due') for e in day_events)
        self.detail.summary.setText(ui_text(f'{attention} требуют внимания.\nТолько чтение · TEST MODE.'))
        # Attach actions to day-inspector cards without changing their styling.
        for index, entry in enumerate(day_events):
            item = self.detail.items.itemAt(index)
            card = item.widget() if item is not None else None
            if card is not None and not entry.archived:
                card.setProperty('liveTaskId', entry.task_id)
                card.setCursor(Qt.CursorShape.PointingHandCursor)
                card.setToolTip('Открыть задачу на главном экране')
                for child in card.findChildren(QLabel):
                    child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
                card.installEventFilter(self)
        if self.mode == 'День':
            for child in self.calendar.day.body.findChildren(QLabel):
                if child.text() == 'РАСПИСАНИЕ ДНЯ · ДЕМО':
                    child.setText(ui_text('РАСПИСАНИЕ ДНЯ · TEST MODE'))
                elif child.text() == 'На выбранную дату демонстрационных задач нет.':
                    child.setText('На выбранную дату задач нет.')

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            task_id = watched.property('liveTaskId') if isinstance(watched, QFrame) else None
            if task_id:
                self.task_requested.emit(str(task_id))
                return True
        return super().eventFilter(watched, event)
