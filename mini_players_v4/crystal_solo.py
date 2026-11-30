"""Crystal MiniPlayer V4 — isolated, visual-first PyQt6 review window.

This module intentionally does NOT import TaskTimer, SQLite, cloud, AI or the
other three mini-players. All shown numbers are frozen demonstration values.
No persistent state or user data is read/written.
"""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPoint, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap, QPen, QLinearGradient, QBrush, QPolygon, QRegion
from PyQt6.QtWidgets import QWidget, QPushButton, QMenu, QApplication

_ASSETS = Path(__file__).resolve().parent / 'assets'
COMPACT_SIZE = (184, 216)
EXPANDED_SIZE = (480, 174)
DEMO_TITLE = 'Обновление базы 1С'
DEMO_REMAINING = '01:42:18'
DEMO_SPENT = '02:37:42'
DEMO_DEADLINE = '15:00'
DEMO_PROGRESS = 58


class CrystalSoloV4(QWidget):
    """Standalone crystal UI; no shared widget/layout from other players."""
    def __init__(self, compact=True):
        super().__init__()
        self._compact = bool(compact)
        self._pinned = False
        self._running = False
        self._stopped = False
        self._drag_offset = None
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer V4 — Кристалл · VISUAL DEMO')
        self.setToolTip('VISUAL DEMO: время не отсчитывается; нет связи с базой и облаком')
        self._compact_art = QPixmap(str(_ASSETS / 'crystal_solo_compact.png'))
        self._expanded_art = QPixmap(str(_ASSETS / 'crystal_solo_expanded.png'))
        if self._compact_art.isNull() or self._expanded_art.isNull():
            raise FileNotFoundError('Отсутствуют изображения мини-плеера Кристалл V4')
        self._buttons = {}
        self._add_button('play', '▶', 'ДЕМО: запустить', self._play)
        self._add_button('pause', 'Ⅱ', 'ДЕМО: пауза', self._pause)
        self._add_button('stop', '■', 'ДЕМО: остановить', self._stop)
        self._add_button('add', '+', 'Добавление задачи станет доступно после интеграции', lambda: None, enabled=False)
        self._add_button('open', '↗  Открыть TaskTimer', 'Откроется после интеграции V4', lambda: None, enabled=False)
        self._add_button('pin', '◇', 'Поверх всех окон', self.toggle_pin)
        self._add_button('mode', '↙', 'Свернуть до кристалла', self.toggle_mode)
        self._add_button('close', '×', 'Закрыть', self.close)
        self._add_button('core', '▶', 'ДЕМО: старт / пауза', self._toggle_running)
        self._apply_mode()

    def _add_button(self, name, title, hint, callback, *, enabled=True):
        b = QPushButton(title, self)
        b.setObjectName('crystal_' + name)
        b.setToolTip(hint)
        b.setEnabled(enabled)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(callback)
        b.setStyleSheet('''
            QPushButton {background:rgba(35,22,52,225);border:1px solid #795687;
               border-radius:8px;color:#F3E9FB;font:600 12px "Segoe UI";padding:0;}
            QPushButton:hover:enabled {background:#694082;border-color:#E5A7FF;}
            QPushButton:pressed:enabled {background:#874DA3;}
            QPushButton:disabled {color:#9C8CA8;background:rgba(34,30,47,195);border-color:#594563;}
            QPushButton#crystal_pause {background:#653153;color:#FFD4AA;border-color:#DC986F;}
            QPushButton#crystal_core {border:2px solid #AC6FEA;border-radius:30px;
                color:#FFD2AD;font:700 27px "Segoe UI";background:rgba(18,10,29,205);}
        ''')
        self._buttons[name] = b
        return b

    def _apply_mode(self):
        self.setFixedSize(*(COMPACT_SIZE if self._compact else EXPANDED_SIZE))
        # The compact window follows the angular shape, rather than blocking a
        # large rectangular region of the desktop with transparent pixels.
        if self._compact:
            self.setMask(QRegion(QPolygon([
                QPoint(89,6),QPoint(135,37),QPoint(161,97),QPoint(177,160),
                QPoint(152,188),QPoint(92,215),QPoint(26,188),QPoint(7,159),
                QPoint(23,97),QPoint(49,37)
            ])))
        else:
            self.clearMask()
        for b in self._buttons.values():
            b.hide()
        if self._compact:
            self._buttons['core'].setGeometry(64,68,56,56)
            self._buttons['core'].show()
        else:
            locations = {
                'play':(166,132,31,28),'pause':(201,132,31,28),
                'stop':(236,132,31,28),'add':(271,132,31,28),
                'open':(308,132,151,28),
                'pin':(399,20,22,22),'mode':(425,20,22,22),'close':(451,20,22,22),
            }
            for k,(x,y,w,h) in locations.items():
                self._buttons[k].setGeometry(x,y,w,h)
                self._buttons[k].show()
        self._refresh()
        self.update()

    def _refresh(self):
        self._buttons['core'].setText('Ⅱ' if self._running else '▶')
        self._buttons['play'].setEnabled(not self._running)
        self._buttons['pause'].setEnabled(self._running)
        self._buttons['stop'].setEnabled(not self._stopped)
        self._buttons['pin'].setText('◆' if self._pinned else '◇')

    def _play(self):
        self._running = True
        self._stopped = False
        self._refresh(); self.update()

    def _pause(self):
        self._running = False
        self._refresh(); self.update()

    def _stop(self):
        self._running = False
        self._stopped = True
        self._refresh(); self.update()

    def _toggle_running(self):
        self._pause() if self._running else self._play()

    def toggle_pin(self):
        self._pinned = not self._pinned
        old = self.pos()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._pinned)
        self.show()
        self.move(old)
        self._refresh()

    def toggle_mode(self):
        old = self.pos()
        self._compact = not self._compact
        self._apply_mode()
        self.move(old)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction('Развернуть' if self._compact else 'Свернуть', self.toggle_mode)
        menu.addAction('Открепить' if self._pinned else 'Поверх всех окон', self.toggle_pin)
        menu.addSeparator()
        menu.addAction('Закрыть', self.close)
        menu.exec(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_mode()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    @staticmethod
    def _text(p, value, rect, size, color='#F8EEFC', bold=False, align=None):
        font=QFont('Segoe UI')
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(color))
        flags=align or (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        p.drawText(QRectF(*rect),flags,value)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(self.rect(), self._compact_art if self._compact else self._expanded_art)
        if self._compact:
            self._paint_compact(p)
        else:
            self._paint_expanded(p)
        p.end()

    def _paint_compact(self, p):
        self._text(p, DEMO_REMAINING, (16,151,152,29), 23, '#FFF0F6', True,
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self._text(p, 'VISUAL DEMO', (38,181,108,12), 8, '#EED7FA', True,
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)

    def _paint_expanded(self, p):
        self._text(p, DEMO_TITLE, (166,25,219,23), 14, '#F8EDFF', True)
        self._text(p, DEMO_REMAINING, (166,53,160,38), 28, '#F7D3FC', True)
        self._text(p, 'до окончания', (167,88,141,15), 10, '#C8B6D4')
        self._text(p, 'Затрачено', (334,56,66,14), 10, '#B9A5C6')
        self._text(p, DEMO_SPENT, (334,70,70,14), 11, '#E6DAEF')
        self._text(p, 'Срок', (411,56,53,14), 10, '#B9A5C6')
        self._text(p, DEMO_DEADLINE, (411,70,54,14), 11, '#E6DAEF')
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#3A3048'))
        p.drawRoundedRect(QRectF(166,109,256,6),3,3)
        grad=QLinearGradient(166,0,166+256,0)
        grad.setColorAt(0,QColor('#A46EFF'))
        grad.setColorAt(.65,QColor('#DA81F3'))
        grad.setColorAt(1,QColor('#F2B67F'))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(166,109,256*DEMO_PROGRESS/100,6),3,3)
        self._text(p, f'{DEMO_PROGRESS}%', (428,101,43,22), 11, '#EFE0F3', True)
        self._text(p, 'VISUAL DEMO · время не отсчитывается',
                   (166,159,295,12), 9, '#B9A2C7')


def main():
    import sys
    compact = '--expanded' not in sys.argv[1:]
    app = QApplication(sys.argv)
    win = CrystalSoloV4(compact=compact)
    win.show()
    area=app.primaryScreen().availableGeometry()
    win.move(area.center()-win.rect().center())
    return app.exec()
