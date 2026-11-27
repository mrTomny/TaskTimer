"""Entry point for an isolated local demo. No TaskTimer.py import."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication
from .theme import FONT,STYLE
from .window import CalendarV4Window


def main(argv=None):
    parser=argparse.ArgumentParser(description="TaskTimer 4.0 Calendar — isolated Visual First demo")
    size=parser.add_mutually_exclusive_group()
    size.add_argument("--wide",action="store_true")
    size.add_argument("--compact",action="store_true")
    parser.add_argument("--screenshot",metavar="PNG",help="Save real PyQt6 window screenshot to an explicitly provided path")
    args=parser.parse_args(argv)
    app=QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setFont(QFont(FONT,10))
    app.setStyleSheet(STYLE)
    window=CalendarV4Window("wide" if args.wide else "compact")
    window.show()
    if args.screenshot:
        def capture():
            path=Path(args.screenshot).expanduser().resolve()
            if not path.parent.exists():
                print(f"FAIL: screenshot parent folder does not exist: {path.parent}",file=sys.stderr)
                app.exit(2);return
            if not window.grab().save(str(path),"PNG"):
                print("FAIL: PyQt6 could not save the screenshot",file=sys.stderr)
                app.exit(2);return
            print(f"PASS: real PyQt6 screenshot saved: {path}")
            app.quit()
        QTimer.singleShot(750,capture)
    return app.exec()

if __name__=="__main__":
    raise SystemExit(main())
