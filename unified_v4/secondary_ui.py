"""Graphite/copper secondary controls for Unified TaskTimer V4 TEST.

These widgets have no persistence or timer scheduler. The reschedule dialog
returns the exact original date/time contract; the host emits existing events.
"""
from __future__ import annotations

import calendar
from datetime import datetime, timedelta, timezone

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget,
)

from tabs.dialogs import smart_parse_datetime
from .modals import COMPACT_MODAL_STYLE, STYLE, action, label, setup_modal


# Styling is scoped to the real popup; no QApplication-wide palette mutation.
V4_MENU_STYLE = """
QMenu {
    background-color:#191B24;
    color:#F2F0F3;
    border:1px solid #A16A49;
    border-radius:9px;
    padding:6px;
    font:12px 'Segoe UI';
}
QMenu::item {
    background:transparent;
    color:#F1EEF1;
    padding:8px 24px 8px 13px;
    margin:2px 0;
    border-radius:5px;
}
QMenu::item:selected { background-color:#62402F; color:#FFF5E9; }
QMenu::item:disabled { color:#73747D; }
QMenu::separator { height:1px; background:#44404B; margin:5px 9px; }
"""

V4_CALENDAR_STYLE = """
QFrame#v4CalendarBody {background:#1B1C25; border:1px solid #413D47; border-radius:9px;}
QLabel#v4MonthTitle {font:bold 15px 'Segoe UI'; color:#F3F1F2;}
QLabel#v4Weekday {font:bold 11px 'Segoe UI'; color:#ADB0BC;}
QPushButton#v4DateCell {
    background:#242630; color:#E5E3E8; border:1px solid #393D48;
    border-radius:6px; padding:0px; min-height:28px;
    font:12px 'Segoe UI';
}
QPushButton#v4DateCell:hover {background:#44342F; border:1px solid #E69B64;}
QPushButton#v4DateCell[selected="true"] {
    background:#965A35; border:1px solid #F4AF79;
    color:#FFF6E8; font:bold 12px 'Segoe UI';
}
QPushButton#v4DateCell[weekend="true"] {color:#E7AF8D;}
QPushButton#v4DateCell:disabled {background:#1D1F27; border-color:#252833; color:#61616A;}
"""

# The compact modal's generic padding/min-height can vertically clip editable
# controls on Windows (especially at 125–150% DPI). Give the two deadline
# controls an explicit content height and keep their text unobstructed.
RESCHEDULE_FIELD_STYLE = """
QLineEdit#v4RescheduleDate {
    background-color:#11151E; color:#F5F2F3;
    border:1px solid #54505E; border-radius:8px;
    padding:0px 10px; min-height:0px;
    font:13px 'Segoe UI';
}
QLineEdit#v4RescheduleDate:focus { border:1px solid #F4A464; }
QComboBox#v4RescheduleTime {
    background-color:#11151E; color:#F5F2F3;
    border:1px solid #54505E; border-radius:8px;
    padding:0px 8px; min-height:0px;
    font:13px 'Segoe UI';
}
QComboBox#v4RescheduleTime:focus { border:1px solid #F4A464; }
QComboBox#v4RescheduleTime QLineEdit {
    background:transparent; color:#F5F2F3;
    border:none; border-radius:0px; padding:0px;
    margin:0px; min-height:0px;
    font:13px 'Segoe UI';
}
"""

MONTHS = (
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
)
WEEKDAYS = ('Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс')


def make_v4_menu(parent):
    """Create a real QMenu with the shared V4 popup appearance."""
    menu = QMenu(parent)
    menu.setObjectName('unifiedV4Popup')
    menu.setStyleSheet(V4_MENU_STYLE)
    return menu


class V4DatePickerDialog(QDialog):
    """A fully Qt-based, native-free month selector, preserving dd.MM.yyyy."""
    def __init__(self, parent=None, current_date_text=''):
        super().__init__(parent)
        selected = QDate.fromString(current_date_text.strip(), 'dd.MM.yyyy')
        self.selected_date = selected if selected.isValid() else QDate.currentDate()
        self.display_month = QDate(self.selected_date.year(), self.selected_date.month(), 1)
        outer = setup_modal(self, 'Выбор даты', 'calendar', 358, 382)
        self._modal_title.use_compact_height()
        self.setStyleSheet(STYLE + COMPACT_MODAL_STYLE + V4_CALENDAR_STYLE)
        outer.setContentsMargins(11, 9, 11, 10)
        outer.setSpacing(8)

        body = QFrame()
        body.setObjectName('v4CalendarBody')
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(9, 9, 9, 9)
        body_layout.setSpacing(7)
        outer.addWidget(body)

        heading = QHBoxLayout()
        heading.setSpacing(6)
        prev = action('‹', lambda: self.move_month(-1))
        nxt = action('›', lambda: self.move_month(1))
        prev.setFixedWidth(34)
        nxt.setFixedWidth(34)
        self.month_title = label('', 'v4MonthTitle')
        self.month_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.addWidget(prev)
        heading.addWidget(self.month_title, 1)
        heading.addWidget(nxt)
        body_layout.addLayout(heading)

        grid = QGridLayout()
        grid.setSpacing(4)
        for col, text in enumerate(WEEKDAYS):
            day_name = label(text, 'v4Weekday')
            day_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(day_name, 0, col)
        self.cells = []
        for idx in range(42):
            cell = QPushButton('')
            cell.setObjectName('v4DateCell')
            cell.setFixedHeight(30)
            cell.setProperty('weekend', 'true' if idx % 7 >= 5 else 'false')
            cell.clicked.connect(lambda _checked=False, i=idx: self.select_cell(i))
            grid.addWidget(cell, 1 + idx // 7, idx % 7)
            self.cells.append(cell)
        body_layout.addLayout(grid)

        buttons = QHBoxLayout()
        buttons.setSpacing(7)
        today = action('Сегодня', self.go_today)
        ok = action('Выбрать', self.accept, 'v4Primary')
        cancel = action('Отмена', self.reject)
        buttons.addWidget(today, 1)
        buttons.addWidget(ok, 1)
        buttons.addWidget(cancel, 1)
        outer.addLayout(buttons)
        self._refresh()

    def _refresh(self):
        year, month = self.display_month.year(), self.display_month.month()
        self.month_title.setText(f'{MONTHS[month-1]} {year}')
        leading = QDate(year, month, 1).dayOfWeek() - 1
        days = calendar.monthrange(year, month)[1]
        for idx, cell in enumerate(self.cells):
            number = idx - leading + 1
            valid = 1 <= number <= days
            cell.setEnabled(valid)
            cell.setText(str(number) if valid else '')
            cell.setProperty('v4DayNumber', number if valid else 0)
            selected = (valid and self.selected_date == QDate(year, month, number))
            cell.setProperty('selected', 'true' if selected else 'false')
            cell.style().unpolish(cell)
            cell.style().polish(cell)
            cell.update()

    def move_month(self, direction):
        next_month = self.display_month.addMonths(direction)
        if next_month.isValid():
            self.display_month = next_month
            self._refresh()

    def select_cell(self, index):
        day = self.cells[index].property('v4DayNumber')
        if day:
            self.selected_date = QDate(self.display_month.year(), self.display_month.month(), int(day))
            self._refresh()

    def go_today(self):
        self.selected_date = QDate.currentDate()
        self.display_month = QDate(self.selected_date.year(), self.selected_date.month(), 1)
        self._refresh()


def choose_v4_date(parent, current_date_text):
    picker = V4DatePickerDialog(parent, current_date_text)
    if picker.exec() == QDialog.DialogCode.Accepted:
        return picker.selected_date.toString('dd.MM.yyyy')
    return None


class V4RescheduleDialog(QDialog):
    """Existing RescheduleDialog constructor and result API, with new V4 UI."""
    def __init__(self, parent=None, current_date='', current_time='', tz_offset=3):
        super().__init__(parent)
        self.tz_offset = tz_offset
        self.base_date_str = current_date or QDate.currentDate().toString('dd.MM.yyyy')
        tz = timezone(timedelta(hours=tz_offset))
        self.base_time_str = current_time or (datetime.now(tz) + timedelta(hours=1)).strftime('%H:%M')

        # A small height allowance prevents two editable rows from overlapping
        # at Windows font scaling; the surrounding modal remains compact.
        outer = setup_modal(self, 'Перенос задачи', 'calendar', 492, 294)
        self._modal_title.use_compact_height()
        self.setStyleSheet(STYLE + COMPACT_MODAL_STYLE + RESCHEDULE_FIELD_STYLE)
        outer.setContentsMargins(12, 8, 12, 10)
        outer.setSpacing(7)

        details = QFrame()
        details.setObjectName('modalPanel')
        fields = QVBoxLayout(details)
        fields.setContentsMargins(10, 9, 10, 9)
        fields.setSpacing(7)
        outer.addWidget(details)

        self.date_input = QLineEdit(self.base_date_str)
        self.date_input.setObjectName('v4RescheduleDate')
        self.date_input.setFixedHeight(36)
        self.date_input.setPlaceholderText('ДД.ММ.ГГГГ')
        self.btn_calendar = action('▦', self.pick_date)
        self.btn_calendar.setFixedWidth(34)
        self.time_input = QComboBox()
        self.time_input.setObjectName('v4RescheduleTime')
        self.time_input.setEditable(True)
        self.time_input.setFixedHeight(36)
        # Remove the embedded editor's extra frame/padding, which otherwise
        # clips digits even when the combo itself has enough height.
        self.time_input.lineEdit().setFrame(False)
        self.time_input.lineEdit().setTextMargins(0, 0, 0, 0)
        self.time_input.lineEdit().setPlaceholderText('ЧЧ:ММ')
        for hour in range(24):
            for minute in (0, 30):
                self.time_input.addItem(f'{hour:02d}:{minute:02d}')
        self.time_input.setCurrentText(self.base_time_str)

        date_row = QHBoxLayout()
        date_row.setSpacing(6)
        date_row.addWidget(label('Новая дата'), 0)
        date_row.addWidget(self.date_input, 1)
        date_row.addWidget(self.btn_calendar)
        fields.addLayout(date_row)
        time_row = QHBoxLayout()
        time_row.setSpacing(6)
        time_row.addWidget(label('Новое время'), 0)
        time_row.addWidget(self.time_input, 1)
        fields.addLayout(time_row)

        hint = label('Быстрый перенос от исходного срока задачи', 'v4Hint')
        outer.addWidget(hint)
        quick = QHBoxLayout()
        quick.setSpacing(5)
        for title, hours, days in (
            ('+1 час', 1, 0), ('Завтра', 0, 1), ('+3 дня', 0, 3), ('+7 дней', 0, 7),
        ):
            quick.addWidget(action(title, lambda _=False, h=hours, d=days: self.shift_datetime(hours=h, days=d)), 1)
        outer.addLayout(quick)

        footer = QHBoxLayout()
        footer.setSpacing(7)
        footer.addStretch(1)
        footer.addWidget(action('Отмена', self.reject))
        ok = action('Перенести', self.validate_and_accept, 'v4Primary')
        ok.setDefault(True)
        footer.addWidget(ok)
        outer.addLayout(footer)

    def pick_date(self):
        date_text = choose_v4_date(self, self.date_input.text())
        if date_text:
            self.date_input.setText(date_text)

    def shift_datetime(self, hours=0, days=0):
        try:
            base = datetime.strptime(
                f'{self.base_date_str} {self.base_time_str}', '%d.%m.%Y %H:%M'
            )
            new = base + timedelta(hours=hours, days=days)
            self.date_input.setText(new.strftime('%d.%m.%Y'))
            self.time_input.setCurrentText(new.strftime('%H:%M'))
        except (ValueError, OverflowError):
            # Match the original dialog: leave user input unchanged on bad base.
            pass

    def validate_and_accept(self):
        try:
            current_time = self.time_input.currentText()
            new_date, new_time = smart_parse_datetime(
                self.date_input.text(), current_time, self.tz_offset
            )
            self.date_input.setText(new_date)
            self.time_input.setCurrentText(new_time)
        except (ValueError, TypeError):
            # The original dialog allows free text and delegates final parsing
            # to TaskTimer's established reschedule handler.
            pass
        self.accept()

    def get_new_datetime(self):
        return {'date': self.date_input.text().strip(),
                'time': self.time_input.currentText().strip()}
