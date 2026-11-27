"""Launch isolated checklist entry preview: pythonw -B -m visual_checklist_entry_v4.launcher."""
from __future__ import annotations
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .demo_model import make_state
from .window import ChecklistEntryPreview


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='TaskTimer V4 checklist-entry visual demo')
    parser.add_argument('--state', choices=('default', 'empty', 'long'), default='default')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(True)
    window = ChecklistEntryPreview(make_state(args.state))
    window.show()
    screen = window.screen() or app.primaryScreen()
    if screen is not None:
        rect = screen.availableGeometry()
        window.move(rect.center().x() - window.width() // 2,
                    rect.center().y() - window.height() // 2)
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
