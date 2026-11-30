"""Standalone visual demo entry point; never imports TaskTimer.py."""
import argparse
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from .demo_model import make_demo_state
from .window import APPROVED_MARK, DeadlineToastPreview


def main(argv=None):
    parser = argparse.ArgumentParser(description='TaskTimer V4 deadline toast VISUAL DEMO')
    parser.add_argument('--state', choices=('standard', 'short', 'long'), default='standard')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if APPROVED_MARK.is_file():
        app.setWindowIcon(QIcon(str(APPROVED_MARK)))
    dialog = DeadlineToastPreview(make_demo_state(args.state))
    dialog.show()
    dialog.raise_()
    # Keep the Python object alive for the event loop.
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
