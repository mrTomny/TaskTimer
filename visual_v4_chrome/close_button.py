"""Approved V4 window-close control: identical glyph to the main title bar.

All V4 secondary dialogs use this one button instead of font-dependent '×'.
The MAIN V4 title bars (painted directly) remain untouched.  No hover, pressed,
focus or native QPushButton border is drawn, so Windows/QSS cannot introduce a
square around the glyph. A click still invokes the caller's existing close slot.

For every NEW V4 dialog, create V4ChromeCloseButton(existing_close_callback,
parent=titlebar, tooltip='Закрыть окно'); choose the button size according to
its title-bar height. Do not use QPushButton('×') or local QSS close selectors.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QPushButton


class V4ChromeCloseButton(QPushButton):
    """19px painted X matching the main V4 TopBar, no focus/hover square."""

    GLYPH_SIZE = 19
    STROKE = 1.7
    COLOR = '#F5F2F3'

    def __init__(self, on_close, parent=None, *, tooltip='Закрыть окно'):
        super().__init__(parent)
        self.setObjectName('v4ChromeClose')
        self.setText('')  # No font-dependent multiplication sign.
        self.setAccessibleName('Закрыть окно')
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAutoDefault(False)
        self.setDefault(False)
        self.setFlat(True)
        self.setAutoFillBackground(False)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setStyleSheet('''
            QPushButton#v4ChromeClose,
            QPushButton#v4ChromeClose:hover,
            QPushButton#v4ChromeClose:pressed,
            QPushButton#v4ChromeClose:focus {
                background: transparent;
                border: 0px;
                border-radius: 0px;
                padding: 0px;
                margin: 0px;
                min-height: 0px;
                min-width: 0px;
            }
        ''')
        self.clicked.connect(on_close)

    def paintEvent(self, event):
        # Crucial: do not call QPushButton.paintEvent() / QStyle drawControl.
        # QStyle's pressed/focus/hover button frame is the visual regression.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        size = self.GLYPH_SIZE
        scale = size / 20.0
        painter.translate((self.width() - size) / 2.0,
                          (self.height() - size) / 2.0)
        painter.scale(scale, scale)
        pen = QPen(QColor(self.COLOR))
        pen.setWidthF(self.STROKE)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(4, 4), QPointF(16, 16))
        painter.drawLine(QPointF(16, 4), QPointF(4, 16))
        painter.end()
