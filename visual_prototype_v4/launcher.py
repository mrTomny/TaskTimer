"""Runner usable with: python -m visual_prototype_v4.launcher --compact."""
import argparse
import sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
from .workspace import NewVisualWorkspaceV4


def main(argv=None):
    p=argparse.ArgumentParser()
    widths=p.add_mutually_exclusive_group()
    widths.add_argument('--wide',action='store_true')
    widths.add_argument('--compact',action='store_true')
    p.add_argument('--screenshot',type=Path)
    a=p.parse_args(argv)
    app=QApplication(sys.argv[:1])
    app.setApplicationName('TaskTimer 4.0 Visual Demo')
    app.setStyle('Fusion')
    win=NewVisualWorkspaceV4('wide' if a.wide else 'compact')
    win.show()
    if a.screenshot:
        def capture():
            dest=a.screenshot.resolve();dest.parent.mkdir(parents=True,exist_ok=True)
            ok=win.grab().save(str(dest),'PNG')
            print(f'{"PASS" if ok else "FAIL"}: real PyQt6 screenshot: {dest}',flush=True)
            app.exit(0 if ok else 1)
        QTimer.singleShot(1000,capture)
    return app.exec()

if __name__=='__main__':
    raise SystemExit(main())
