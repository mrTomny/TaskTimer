"""Standalone Archive V4 screenshot/preview. No TaskTimer imports or data access.

Run inside TaskTimer-4-DEV:
  .venv-v4-visual\\Scripts\\python.exe -B -m visual_archive_v4.launcher
"""
from __future__ import annotations
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    if root.name != 'TaskTimer-4-DEV' or Path.cwd().resolve() != root:
        raise RuntimeError('Archive V4 demo must start from TaskTimer-4-DEV root.')
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QTimer
    from .window import ArchiveV4Window
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    wide = '--wide' in sys.argv
    window = ArchiveV4Window('wide' if wide else 'compact')
    window.show()
    if '--screenshot' in sys.argv:
        destination = root / '.patch-backups' / 'TaskTimer 4.0 - Archive Visual First Preview' / 'screenshots'
        destination.mkdir(parents=True, exist_ok=True)
        image = destination / ('Archive-Wide-REAL-PyQt6.png' if wide else 'Archive-Compact-REAL-PyQt6.png')
        QTimer.singleShot(900, lambda: print(
            f'[ARCHIVE V4] Screenshot: {image if window.grab().save(str(image), "PNG") else "FAILED"}',
            flush=True))
    print('[ARCHIVE V4] Standalone VISUAL DEMO · real archive is not accessed', flush=True)
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
