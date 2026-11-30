"""Standalone Chrona 4.0 visual entrypoint (does not access a profile)."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys


def main(argv=None):
    ap=argparse.ArgumentParser(description='Chrona 4.0 standalone visual-first prototype')
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--compact',action='store_true')
    mode.add_argument('--wide',action='store_true')
    ap.add_argument('--screenshot',type=Path,help='Capture a REAL PyQt6 window and exit')
    args=ap.parse_args(argv)
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    from .window import AthenaV4Window
    app=QApplication(sys.argv[:1])
    app.setApplicationName('TOMNY LABS Chrona 4.0 VISUAL DEMO')
    win=AthenaV4Window('wide' if args.wide else 'compact')
    win.show()
    if args.screenshot:
        def capture():
            path=args.screenshot.expanduser().resolve()
            path.parent.mkdir(parents=True,exist_ok=True)
            ok=win.grab().save(str(path),'PNG')
            print(f'{"PASS" if ok else "FAIL"}: real PyQt6 Athena screenshot: {path}',flush=True)
            app.exit(0 if ok else 1)
        QTimer.singleShot(1100,capture)
    return app.exec()


if __name__=='__main__':
    raise SystemExit(main())
