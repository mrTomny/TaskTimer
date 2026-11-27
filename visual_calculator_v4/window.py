"""V4 calculator standalone visual preview. All operations are in-memory demo only.

Does not import or access TaskTimer state. NOT integrated with Unified V4.
"""
from __future__ import annotations
from pathlib import Path
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)
from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import DEMO_HISTORY, DemoExpressionError, calculate, format_result
from .theme import STYLE

MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def label(text, role=None, wrap=False):
    item = QLabel(text)
    item.setWordWrap(wrap)
    if role:
        item.setObjectName(role)
    return item


class CopperTitleBar(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.origin = None
        self.setFixedHeight(40)
        self.close_button = V4ChromeCloseButton(
            host.reject, parent=self, tooltip='Закрыть калькулятор · ДЕМО')
        self.close_button.setFixedSize(26, 24)

    def resizeEvent(self, event):
        self.close_button.move(self.width() - 33, 7)
        super().resizeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = self.width()
        gradient = QLinearGradient(0, 0, width, 0)
        for position, color in ((0, '#12151C'), (.58, '#191A22'), (.86, '#70402D'), (1, '#161920')):
            gradient.setColorAt(position, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(1, 1, width - 2, 38), 8, 8)
        painter.setBrush(QColor(176, 92, 53, 68))
        painter.drawPolygon(QPolygonF([
            QPointF(width * .68, 1), QPointF(width * .88, 1),
            QPointF(width * .80, 38), QPointF(width * .61, 38),
        ]))
        painter.setPen(QPen(QColor('#B97A50'), 1))
        painter.drawLine(QPointF(width * .76, 1), QPointF(width * .65, 38))
        painter.setPen(QColor('#6B483D'))
        painter.drawLine(1, 39, width - 1, 39)
        logo = QPixmap(str(MARK))
        if not logo.isNull():
            painter.drawPixmap(10, 6, 27, 27, logo)
        painter.setPen(QColor('#F3F1F2'))
        painter.setFont(QFont('Segoe UI', 10, QFont.Weight.DemiBold))
        painter.drawText(QRectF(44, 1, max(0, width - 87), 37),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         'TaskTimer 4.0  |  TOMNY LABS')
        painter.end()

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


class CalculatorVisualPreview(QDialog):
    """Independent preview of legacy calculator arrangement, not its engine."""
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Калькулятор · VISUAL DEMO')
        if MARK.is_file():
            self.setWindowIcon(QIcon(str(MARK)))
        self.setStyleSheet(STYLE)
        self.resize(356, 465)
        self.setMinimumSize(344, 452)
        self._history = list(DEMO_HISTORY)
        self._result_shown = True
        self._expression_error = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('shell')
        main = QVBoxLayout(shell)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        main.addWidget(CopperTitleBar(self))

        inner = QWidget()
        inner.setObjectName('content')
        body = QVBoxLayout(inner)
        body.setContentsMargins(10, 7, 10, 7)
        body.setSpacing(6)
        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(1)
        heading.addWidget(label('Калькулятор', 'headline'))
        heading.addWidget(label('Быстрые расчёты', 'hint'))
        header.addLayout(heading, 1)
        header.addWidget(label('VISUAL DEMO', 'demoBadge'))
        body.addLayout(header)

        display_card = QFrame()
        display_card.setObjectName('displayCard')
        display = QVBoxLayout(display_card)
        display.setContentsMargins(10, 6, 10, 6)
        display.setSpacing(2)
        display.addWidget(label('ВЫРАЖЕНИЕ', 'section'))
        self.expression = QLineEdit('1250 + 480')
        self.expression.setObjectName('expression')
        self.expression.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.expression.setMaxLength(80)
        self.expression.setToolTip('Можно вводить числа и простые выражения с клавиатуры')
        self.expression.returnPressed.connect(self.evaluate)
        self.expression.textEdited.connect(self.on_edit)
        display.addWidget(self.expression)
        results = QHBoxLayout()
        results.addWidget(label('РЕЗУЛЬТАТ · ДЕМО', 'section'))
        results.addStretch(1)
        self.answer = label('1 730', 'answer')
        self.answer.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.answer.setMinimumHeight(30)
        results.addWidget(self.answer)
        display.addLayout(results)
        body.addWidget(display_card)

        keys = QGridLayout()
        keys.setHorizontalSpacing(5)
        keys.setVerticalSpacing(5)
        rows = (
            ('7', '8', '9', '÷'),
            ('4', '5', '6', '×'),
            ('1', '2', '3', '−'),
            ('C', '0', '=', '+'),
        )
        self.keys = {}
        for row, cells in enumerate(rows):
            for column, symbol in enumerate(cells):
                key = QPushButton(symbol)
                key.setObjectName('equalsKey' if symbol == '=' else
                                  'actionKey' if symbol in '÷×−+C' else 'calcKey')
                key.setToolTip('Очистить' if symbol == 'C' else
                               'Вычислить · только локальный деморежим' if symbol == '=' else
                               f'Ввести {symbol}')
                key.clicked.connect(lambda _checked=False, symbol=symbol: self.press_key(symbol))
                keys.addWidget(key, row, column)
                self.keys[symbol] = key
        body.addLayout(keys)

        history_card = QFrame()
        history_card.setObjectName('historyCard')
        history_layout = QVBoxLayout(history_card)
        history_layout.setContentsMargins(8, 5, 8, 5)
        history_layout.setSpacing(2)
        row = QHBoxLayout()
        row.addWidget(label('ИСТОРИЯ ВЫЧИСЛЕНИЙ', 'section'))
        row.addStretch(1)
        row.addWidget(label('ЛОКАЛЬНО · ДЕМО', 'hint'))
        history_layout.addLayout(row)
        self.history_view = QTextBrowser()
        self.history_view.setObjectName('history')
        self.history_view.setOpenExternalLinks(False)
        self.history_view.setMinimumHeight(44)
        self.history_view.setMaximumHeight(62)
        history_layout.addWidget(self.history_view)
        body.addWidget(history_card)
        self._update_history()

        body.addWidget(label('● ДЕМО · Расчёты не сохраняются', 'hint'))
        main.addWidget(inner, 1)
        outer.addWidget(shell)

    def _update_history(self):
        from html import escape
        entries = self._history[-12:]
        self.history_view.setHtml('<div style="color:#C7C9D2;">' + '<br>'.join(
            f'<span style="color:#AEB3C0;">{escape(exp)}</span>'
            f' &nbsp; = &nbsp; <b style="color:#EAB086;">{escape(result)}</b>'
            for exp, result in reversed(entries)) + '</div>')

    def on_edit(self, _):
        self._result_shown = False
        self._expression_error = False
        self.answer.setText('—')

    def press_key(self, symbol):
        if symbol == 'C':
            self.expression.clear()
            self.answer.setText('—')
            self._result_shown = False
            self._expression_error = False
            return
        if symbol == '=':
            self.evaluate()
            return
        if self._result_shown or self._expression_error:
            self.expression.clear()
            self._result_shown = False
            self._expression_error = False
        current = self.expression.text()
        # Starting a new local calculation after an initialized demo expression.
        self.expression.setText((current + symbol)[:80])
        self.answer.setText('—')

    def evaluate(self):
        expression = self.expression.text()
        try:
            answer = format_result(calculate(expression))
        except DemoExpressionError as exc:
            self.answer.setText('Ошибка')
            self.answer.setToolTip(str(exc))
            self._expression_error = True
            return
        self.answer.setToolTip('')
        self.answer.setText(answer)
        self._history.append((expression, answer))
        self._history = self._history[-12:]
        self._update_history()
        self._result_shown = True
