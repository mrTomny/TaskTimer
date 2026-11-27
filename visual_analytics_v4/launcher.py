"""Only launches standalone read-only Analytics VISUAL DEMO, never TaskTimer.py."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys


def main(argv=None):
    parser=argparse.ArgumentParser(description='TaskTimer 4.0 standalone Analytics VISUAL DEMO')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--compact',action='store_true')
    group.add_argument('--wide',action='store_true')
    parser.add_argument('--screenshot',type=Path,help='Capture actual PyQt6 rendering and exit')
    args=parser.parse_args(argv)
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    from .window import AnalyticsV4Window
    app=QApplication(sys.argv[:1]);app.setApplicationName('TaskTimer Analytics 4.0 VISUAL DEMO')
    view=AnalyticsV4Window('wide' if args.wide else 'compact')
    view.show()
    if args.screenshot:
        def capture():
            path=args.screenshot.expanduser().resolve()
            path.parent.mkdir(parents=True,exist_ok=True)
            ok=view.grab().save(str(path),'PNG')
            print(('PASS' if ok else 'FAIL')+f': Real PyQt6 screenshot: {path}',flush=True)
            app.exit(0 if ok else 1)
        QTimer.singleShot(800,capture)
    return app.exec()

if __name__=='__main__':
    raise SystemExit(main())
