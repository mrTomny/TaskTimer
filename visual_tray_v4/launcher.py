"""Standalone tray preview: pythonw -B -m visual_tray_v4.launcher [--no-tray]."""
from __future__ import annotations
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .window import TrayMenuVisualPreview


def main(argv=None):
    parser = argparse.ArgumentParser(description='Standalone visual-only tray menu V4')
    parser.add_argument('--no-tray', action='store_true', help='show menu in window only')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(True)
    widget = TrayMenuVisualPreview(show_tray=not args.no_tray)
    widget.show()
    screen = widget.screen() or app.primaryScreen()
    if screen is not None:
        bounds = screen.availableGeometry()
        widget.move(bounds.center().x() - widget.width() // 2,
                    bounds.center().y() - widget.height() // 2)
    return app.exec()

if __name__ == '__main__':
    raise SystemExit(main())
