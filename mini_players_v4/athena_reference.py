"""Хрона V4: visual review using the approved technological-girl artwork.

These are pixel-preserving screenshots of the approved CONCEPT, with numbers and
controls baked in. This is intentionally NOT a live task reader or assistant.
Standalone DEV-only preview; no TaskTimer imports, database, network or settings.
"""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPixmap, QColor, QFont
from PyQt6.QtWidgets import QApplication, QWidget, QMenu, QToolTip

ASSETS = Path(__file__).resolve().parent / 'assets'
ART_SIZES = {
    'orb': (174, 168),
    'capsule': (452, 93),
    'overview': (455, 240),
    'dialog': (662, 379),
}
MODES = ('orb','capsule','overview','dialog')
MODE_LABELS = {
    'orb': 'Плавающая Хрона',
    'capsule': 'Компактная капсула',
    'overview': 'Обзор задач',
    'dialog': 'Развёрнутый диалог',
}
SCALES = (0.65, 0.75, 0.85, 1.0)
DEFAULT_MODE = 'capsule'
DEFAULT_SCALE = 0.75


def scaled_size(original, factor):
    return tuple(round(value * factor) for value in original)


class AthenaApprovedReferenceV4(QWidget):
    """One separate floating PyQt6 window. Art only; not a real chat/voice client."""
    def __init__(self, mode=DEFAULT_MODE, scale=DEFAULT_SCALE):
        if mode not in MODES or scale not in SCALES:
            raise ValueError('Неизвестный режим или масштаб Хроны')
        super().__init__()
        self._mode = mode
        self._scale = scale
        self._pinned = False
        self._drag_offset = None
        self._press_point = None
        self._art = {}
        for name, expected in ART_SIZES.items():
            pixmap = QPixmap(str(ASSETS / f'athena_{name}.png'))
            if pixmap.isNull() or (pixmap.width(), pixmap.height()) != expected:
                raise ValueError(f'Графический ресурс Хроны отсутствует или повреждён: {name}')
            self._art[name] = pixmap
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setWindowTitle('Хрона V4 — утверждённый визуальный концепт (DEMO)')
        self.setToolTip('Визуальный эталон: чат, задачи и иконки пока не подключены.')
        self._apply_geometry()

    def _apply_geometry(self):
        center = self.frameGeometry().center()
        self.setFixedSize(*scaled_size(ART_SIZES[self._mode], self._scale))
        if self.isVisible():
            self.move(center - self.rect().center())
        self.update()

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError(f'Недоступный режим: {mode}')
        self._mode = mode
        self._apply_geometry()

    def set_scale(self, scale):
        if scale not in SCALES:
            raise ValueError('Недоступный масштаб')
        self._scale = scale
        self._apply_geometry()

    def toggle_topmost(self):
        pos = self.pos()
        self._pinned = not self._pinned
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._pinned)
        self.show()
        self.move(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pixmap = self._art[self._mode]
        painter.drawPixmap(self.rect(), pixmap)
        self._paint_identity(painter, pixmap)
        painter.end()

    def _paint_identity(self, painter, pixmap):
        """Replace baked legacy labels only, without editing the master PNGs.

        Adjacent clean pixels on the same rows supply the background. The
        functional subclass still overlays its own live values and controls.
        """
        fields = {
            'capsule': (((128, 24, 69, 23), (198, 24, 39, 23), 'Хрона', 18, True, '#F8F2FF'),),
            'overview': (
                ((134, 25, 78, 25), (220, 25, 105, 25), 'Хрона', 21, True, '#F8F2FF'),
                ((66, 188, 174, 24), (245, 188, 120, 24), 'Спросите Хрону...', 16, False, '#E2D4F0'),
            ),
            'dialog': (
                ((228, 13, 79, 26), (329, 13, 100, 26), 'Хрона', 21, True, '#F8F2FF'),
                ((215, 325, 180, 27), (405, 325, 130, 27), 'Спросите Хрону...', 16, False, '#D4C3E7'),
            ),
        }.get(self._mode, ())
        painter.save()
        painter.scale(self.width()/pixmap.width(), self.height()/pixmap.height())
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        for dest, source, text, size, bold, color in fields:
            rect = QRectF(*dest)
            painter.save()
            painter.setClipRect(rect)
            painter.drawPixmap(rect, pixmap, QRectF(*source))
            font = QFont('Segoe UI')
            font.setPixelSize(size)
            font.setBold(bold)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(rect.adjusted(2, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            painter.restore()
        painter.restore()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        styles = menu.addMenu('Режим Хроны')
        for name in MODES:
            item = styles.addAction(MODE_LABELS[name])
            item.setCheckable(True)
            item.setChecked(self._mode == name)
            item.triggered.connect(lambda checked=False, value=name: self.set_mode(value))
        zoom = menu.addMenu('Размер окна')
        for value in SCALES:
            item = zoom.addAction(f'{round(value * 100)}%')
            item.setCheckable(True)
            item.setChecked(self._scale == value)
            item.triggered.connect(lambda checked=False, chosen=value: self.set_scale(chosen))
        menu.addAction('Открепить' if self._pinned else 'Поверх всех окон', self.toggle_topmost)
        menu.addSeparator()
        menu.addAction('Закрыть', self.close)
        menu.exec(event.globalPos())

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_mode(MODES[(MODES.index(self._mode) + 1) % len(MODES)])
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_point = event.position().toPoint()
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
        if event.button() == Qt.MouseButton.LeftButton and self._press_point is not None:
            if (event.position().toPoint() - self._press_point).manhattanLength() < 6:
                # In the approved artwork the close and pin graphics are *baked*.
                # Handle them only in their known locations; all other demo
                # 'buttons' are deliberately nonfunctional and visibly disclosed.
                x, y = event.position().x() / self.width(), event.position().y() / self.height()
                if self._mode != 'orb' and x > 0.91 and y < 0.24:
                    self.close()
                elif self._mode != 'orb' and 0.79 < x < 0.92 and y < 0.24:
                    self.toggle_topmost()
                else:
                    QToolTip.showText(event.globalPosition().toPoint(),
                        'Демонстрация внешнего вида: функции Хроны пока не подключены.', self)
            self._drag_offset = None
            self._press_point = None
            event.accept()
        else:
            self._drag_offset = None
            self._press_point = None
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.set_mode(MODES[(MODES.index(self._mode) + 1) % len(MODES)])
        else:
            super().keyPressEvent(event)


def main(argv=None):
    import sys, argparse
    parser = argparse.ArgumentParser(description='Хрона V4 approved visual only')
    parser.add_argument('--mode', choices=MODES, default=DEFAULT_MODE)
    parser.add_argument('--scale', type=int, choices=(65,75,85,100), default=75)
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    window = AthenaApprovedReferenceV4(args.mode, args.scale / 100)
    window.show()
    screen = app.primaryScreen()
    if screen is not None:
        area = screen.availableGeometry()
        window.move(area.center() - window.rect().center())
    return app.exec()
