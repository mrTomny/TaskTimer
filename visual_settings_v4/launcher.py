"""TaskTimer Settings 4.0 standalone VISUAL DEMO entrypoint."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path


def main(argv=None):
    parser=argparse.ArgumentParser(description='Standalone Settings 4.0 VISUAL FIRST')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--compact',action='store_true')
    group.add_argument('--wide',action='store_true')
    parser.add_argument('--screenshot',type=Path,help='Save actual PyQt6 screenshot of this window and exit')
    args=parser.parse_args(argv)
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    from .window import SettingsV4Window
    app=QApplication(sys.argv[:1])
    app.setApplicationName('TaskTimer Settings 4.0 VISUAL DEMO')
    window=SettingsV4Window('wide' if args.wide else 'compact')
    window.show()
    if args.screenshot:
        def capture():
            target=args.screenshot.expanduser().resolve()
            target.parent.mkdir(parents=True,exist_ok=True)
            success=window.grab().save(str(target),'PNG')
            print(f'{"PASS" if success else "FAIL"}: real PyQt6 screenshot: {target}',flush=True)
            app.exit(0 if success else 1)
        QTimer.singleShot(900,capture)
    return app.exec()

if __name__=='__main__':
    raise SystemExit(main())
