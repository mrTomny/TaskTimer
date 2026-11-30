"""Run standalone: pythonw -B -m visual_system_messages_v4.launcher --state warning"""
from __future__ import annotations

import argparse
import sys

from PyQt6.QtWidgets import QApplication

from .window import SystemMessagesVisualPreview


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Standalone visual-only system messages V4')
    parser.add_argument('--state', choices=('info', 'warning', 'error'), default='info')
    parser.add_argument('--long', action='store_true', dest='long_text')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(True)
    window = SystemMessagesVisualPreview(args.state, long_text=args.long_text)
    window.show()
    screen = window.screen() or app.primaryScreen()
    if screen is not None:
        rect = screen.availableGeometry()
        window.move(rect.center().x() - window.width() // 2,
                    rect.center().y() - window.height() // 2)
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
