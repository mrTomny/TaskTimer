"""Launches isolated visual-first personal notes; no real data services."""
from __future__ import annotations
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description='TaskTimer V4 Personal Notes RAM-only preview')
    parser.add_argument('--state', choices=('default', 'empty', 'long'), default='default')
    parser.add_argument('--wide', action='store_true')
    args = parser.parse_args(argv)
    from PyQt6.QtWidgets import QApplication
    from .window import PersonalNotesVisualWindow
    app = QApplication(sys.argv[:1])
    app.setApplicationName('TaskTimer 4.0 Personal Notes VISUAL DEMO')
    demo = PersonalNotesVisualWindow(state=args.state, wide=args.wide)
    demo.show()
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
