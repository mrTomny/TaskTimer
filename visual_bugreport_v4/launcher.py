"""Windows: pythonw.exe -B -m visual_bugreport_v4.launcher [--wide]"""
from __future__ import annotations
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .window import BugReportVisualPreview


def main(argv=None):
    parser = argparse.ArgumentParser(description='TaskTimer V4 bug-report standalone visual demo')
    parser.add_argument('--wide', action='store_true', help='Open in wide demo layout')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    dialog = BugReportVisualPreview()
    if args.wide:
        dialog.resize(1050, 700)
    dialog.exec()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
