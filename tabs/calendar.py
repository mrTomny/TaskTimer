from PyQt6.QtWidgets import QCalendarWidget
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QColor, QBrush, QFont
from tabs.themes import get_theme_palette


class ModernCalendarWidget(QCalendarWidget):
    def __init__(self, parent=None, get_theme_cb=None):
        super().__init__(parent)

        self.get_theme_cb = get_theme_cb

        self.setGridVisible(False)
        self.setNavigationBarVisible(True)
        self.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )
        self.setHorizontalHeaderFormat(
            QCalendarWidget.HorizontalHeaderFormat.ShortDayNames
        )
        self.setFont(QFont("Segoe UI", 11))

        self.setStyleSheet("""
            QCalendarWidget {
                background: transparent;
                border: none;
            }

            QCalendarWidget QToolButton {
                background: transparent;
                border: none;
                padding: 6px 10px;
                font-weight: bold;
            }

            QCalendarWidget QToolButton:hover {
                border-radius: 7px;
            }

            QCalendarWidget QSpinBox {
                background: transparent;
                border: none;
                font-weight: bold;
            }

            QCalendarWidget QAbstractItemView {
                selection-background-color: transparent;
                outline: none;
            }
        """)

    def paintCell(self, painter: QPainter, rect: QRectF, date):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        theme = self.get_theme_cb() if self.get_theme_cb else "dark_fantasy"
        pal = get_theme_palette(theme)

        current_month = date.month() == self.monthShown()
        selected = date == self.selectedDate()
        today = date == date.currentDate()
        weekend = date.dayOfWeek() >= 6

        cell = rect.adjusted(4, 4, -4, -4)

        if selected:
            painter.setBrush(QBrush(QColor(pal["in_progress"])))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(cell, 9, 9)
            text_color = "#ffffff"

        elif today:
            painter.setBrush(QBrush(QColor(pal["menu_sel"])))
            painter.setPen(QColor(pal["in_progress"]))
            painter.drawRoundedRect(cell, 9, 9)
            text_color = pal["menu_fg"]

        else:
            painter.setBrush(QBrush(QColor(pal["menu_bg"])))
            painter.setPen(QColor(pal["border"]))
            painter.drawRoundedRect(cell, 9, 9)

            if not current_month:
                text_color = pal["border"]
            elif weekend:
                text_color = pal["history_fg"]
            else:
                text_color = pal["menu_fg"]

        painter.setPen(QColor(text_color))
        painter.setFont(
            QFont(
                "Segoe UI",
                11,
                QFont.Weight.Bold if selected or today else QFont.Weight.Normal
            )
        )
        painter.drawText(
            cell,
            Qt.AlignmentFlag.AlignCenter,
            str(date.day())
        )

        painter.restore()
        
        
class ClassicCalendarWidget(QCalendarWidget):
    def __init__(self, parent=None, get_theme_cb=None):
        super().__init__(parent)
        self.get_theme_cb = get_theme_cb

        self.setGridVisible(False)
        self.setNavigationBarVisible(True)
        self.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setFont(QFont("Segoe UI", 11))

    def paintCell(self, painter: QPainter, rect: QRectF, date):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        theme = self.get_theme_cb() if self.get_theme_cb else "dark_fantasy"
        pal = get_theme_palette(theme)

        fmt = self.dateTextFormat(date)
        selected = date == self.selectedDate()
        today = date == date.currentDate()
        current_month = date.month() == self.monthShown()

        cell = rect.adjusted(4, 4, -4, -4)

        bg = pal["input_bg"]
        border = pal["border"]
        text = pal["menu_fg"]

        if fmt.background().style() != Qt.BrushStyle.NoBrush:
            bg = fmt.background().color().name()

        if fmt.foreground().style() != Qt.BrushStyle.NoBrush:
            text = fmt.foreground().color().name()
        elif not current_month:
            text = pal["border"]
        elif date.dayOfWeek() >= 6:
            text = pal["history_fg"]

        painter.setBrush(QColor(bg))

        if selected:
            painter.setPen(QColor(pal["in_progress"]))
            painter.setBrush(QColor(pal["in_progress"]))
            text = "#ffffff"
        elif today:
            painter.setPen(QColor(pal["in_progress"]))
        else:
            painter.setPen(QColor(border))

        painter.drawRoundedRect(cell, 8, 8)

        painter.setPen(QColor(text))
        painter.setFont(QFont(
            "Segoe UI",
            11,
            QFont.Weight.Bold if selected or today else QFont.Weight.Normal
        ))
        painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, str(date.day()))

        painter.restore()