"""Pixel-faithful Crystal V4 artwork comparison, *not* a functional mini-player.

Renders exactly the approved source artwork; all numbers/icons are baked into
these reference assets. No second timer, TaskTimer imports, SQLite, network,
user profile, Qt settings writes or window state persistence.
"""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QPixmap, QKeyEvent
from PyQt6.QtWidgets import QApplication, QWidget, QMenu, QToolTip

ASSETS = Path(__file__).resolve().parent / 'assets'
# Original PNG dimensions are deliberately untouched. Qt scales them at render time.
COMPACT_ART_SIZE = (228, 253)
EXPANDED_ART_SIZE = (515, 231)
DEFAULT_SCALE = 0.90
AVAILABLE_SCALES = (0.85, 0.90, 0.95, 1.00)


def scaled_size(source_size, factor):
    return tuple(round(dimension * factor) for dimension in source_size)


# Public window-size constants preserve the previous smoke-test contract.
COMPACT_SIZE = scaled_size(COMPACT_ART_SIZE, DEFAULT_SCALE)
EXPANDED_SIZE = scaled_size(EXPANDED_ART_SIZE, DEFAULT_SCALE)

class CrystalApprovedReferenceV4(QWidget):
    """Transparent floating art reference: use for design review only."""
    def __init__(self, compact=True):
        super().__init__()
        self._compact = bool(compact)
        self._scale = DEFAULT_SCALE
        self._pinned = False
        self._drag_offset = None
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setWindowTitle('Кристалл V4 — сравнение с утверждённым концептом (DEMO)')
        self.setToolTip('Статический эталон. Таймер и кнопки на изображении не работают.')
        self._compact_art = QPixmap(str(ASSETS / 'crystal_reference_compact.png'))
        self._expanded_art = QPixmap(str(ASSETS / 'crystal_reference_expanded.png'))
        if self._compact_art.isNull() or self._expanded_art.isNull():
            raise FileNotFoundError('Не найдены утверждённые графические ресурсы Кристалла')
        if (self._compact_art.width(), self._compact_art.height()) != COMPACT_ART_SIZE:
            raise ValueError('Некорректный размер компактной графики')
        if (self._expanded_art.width(), self._expanded_art.height()) != EXPANDED_ART_SIZE:
            raise ValueError('Некорректный размер развёрнутой графики')
        self._set_mode(self._compact)

    def _set_mode(self, compact):
        old_center = self.frameGeometry().center()
        self._compact = bool(compact)
        source_size = COMPACT_ART_SIZE if self._compact else EXPANDED_ART_SIZE
        self.setFixedSize(*scaled_size(source_size, self._scale))
        if not old_center.isNull() and self.isVisible():
            self.move(old_center - self.rect().center())
        self.update()

    def set_scale(self, factor):
        """Resize the Qt window only; keep both approved image files unmodified."""
        if factor not in AVAILABLE_SCALES:
            raise ValueError('Неподдерживаемый масштаб графики')
        self._scale = factor
        self._set_mode(self._compact)

    def toggle_mode(self):
        self._set_mode(not self._compact)

    def toggle_topmost(self):
        pos = self.pos()
        self._pinned = not self._pinned
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._pinned)
        self.show()
        self.move(pos)

    def paintEvent(self, event):
        from PyQt6.QtGui import QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        # Smoothly scale the ORIGINAL pixmap; do not redraw or rasterize assets.
        p.drawPixmap(self.rect(), self._compact_art if self._compact else self._expanded_art)
        p.end()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction('Развёрнутый вид' if self._compact else 'Компактный вид', self.toggle_mode)
        menu.addAction('Открепить' if self._pinned else 'Поверх всех окон', self.toggle_topmost)
        sizes = menu.addMenu('Размер окна')
        for scale in AVAILABLE_SCALES:
            action = sizes.addAction(f'{round(scale * 100)}%')
            action.setCheckable(True)
            action.setChecked(self._scale == scale)
            action.triggered.connect(lambda checked=False, value=scale: self.set_scale(value))
        menu.addSeparator()
        menu.addAction('Закрыть', self.close)
        menu.exec(event.globalPos())

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_mode()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # These are *baked demo buttons* shown solely for visual comparison.
            # Keep clicks safe and tell the reviewer explicitly rather than
            # claiming that backup/task operations or timers were performed.
            x, y = event.position().x(), event.position().y()
            if not self._compact and y >= 170 * self._scale and 75 * self._scale <= x <= 500 * self._scale:
                QToolTip.showText(event.globalPosition().toPoint(),
                                  'Визуальный эталон: кнопки пока не подключены.', self)
                event.accept()
                return
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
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

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.toggle_mode()
        else:
            super().keyPressEvent(event)


def main(argv=None):
    import sys
    args = sys.argv[1:] if argv is None else list(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    widget = CrystalApprovedReferenceV4(compact=('--expanded' not in args))
    widget.show()
    bounds = app.primaryScreen().availableGeometry()
    widget.move(bounds.center() - widget.rect().center())
    return app.exec()
