"""Window-only rounded clipping for the isolated TaskTimer 4.0 TEST host.

Windows paints a frameless top-level window as a rectangle unless the window
shape itself is restricted.  QSS border-radius on UnifiedWorkspaceV4 affects
its painted background, but does not clip the outer QMainWindow or descendants.

This is intentionally scoped to the TEST launcher: no global stylesheet,
no changes to child panel dimensions, no production window changes.
"""
from __future__ import annotations

from PyQt6.QtCore import QObject, QEvent, QRectF
from PyQt6.QtGui import QPainterPath, QRegion


V4_WINDOW_RADIUS = 14  # Same logical px radius as UnifiedWorkspaceV4.


class V4WindowCornerClip(QObject):
    """Keep native window shape matched to the rounded V4 host on resize."""

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        host.installEventFilter(self)
        self.sync()

    def eventFilter(self, watched, event):
        if watched is self.host and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.WindowStateChange,
        ):
            self.sync()
        return False

    def sync(self):
        host = self.host
        if host.isMaximized() or host.isFullScreen():
            # A maximized window must cover the whole monitor, without corners.
            host.clearMask()
            return
        width, height = host.width(), host.height()
        if width <= 0 or height <= 0:
            return
        path = QPainterPath()
        path.addRoundedRect(
            QRectF(0.0, 0.0, float(width), float(height)),
            float(V4_WINDOW_RADIUS), float(V4_WINDOW_RADIUS),
        )
        host.setMask(QRegion(path.toFillPolygon().toPolygon()))


def install_window_corner_clip(host):
    """Install once per V4 TEST top-level host; retain the QObject lifetime."""
    previous = getattr(host, '_v4_corner_clip', None)
    if previous is not None:
        previous.sync()
        return previous
    clip = V4WindowCornerClip(host)
    host._v4_corner_clip = clip
    return clip
