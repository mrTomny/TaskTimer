"""Standalone V4 exit dialog visual demo: pythonw -B -m visual_exit_v4.launcher."""
from __future__ import annotations

import argparse
import sys

from PyQt6.QtWidgets import QApplication

from .demo_model import ExitDemoState
from .window import ExitVisualPreview


def main(argv=None):
    parser = argparse.ArgumentParser(description='Standalone TaskTimer V4 exit dialog visual preview')
    parser.add_argument('--no-tray', action='store_true', help='Demonstrate disabled tray button')
    parser.add_argument('--all-done', action='store_true', help='Demonstrate without incomplete tasks')
    parser.add_argument('--warning-off', action='store_true', help='Demonstrate a disabled exit warning')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    state = ExitDemoState(
        tray_available=not args.no_tray,
        show_exit_warning=not args.warning_off,
        incomplete_tasks=0 if args.all_done else 3,
    )
    dialog = ExitVisualPreview(state)
    dialog.exec()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
