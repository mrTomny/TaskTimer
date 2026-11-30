"""Run in the isolated DEV environment: pythonw -B -m visual_task_confirm_v4.launcher."""
from __future__ import annotations
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .demo_model import make_state
from .window import TaskConfirmationPreview

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Standalone visual-only task confirmation')
    parser.add_argument('--state', choices=['success', 'complete'], default='success')
    parser.add_argument('--long', action='store_true', dest='long_name')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(True)
    window = TaskConfirmationPreview(make_state(args.state, long_name=args.long_name))
    window.show()
    screen = window.screen() or app.primaryScreen()
    if screen is not None:
        rect = screen.availableGeometry()
        window.move(rect.center().x() - window.width() // 2,
                    rect.center().y() - window.height() // 2)
    return app.exec()

if __name__ == '__main__':
    raise SystemExit(main())
