"""Launch only the standalone visual demo. No TaskTimer, AI or DB imports."""
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .window import AthenaHistoryVisualDialog


def main(argv=None):
    parser=argparse.ArgumentParser(description='Standalone visual-only Chrona history preview')
    parser.add_argument('--state', choices=('standard','empty','long'),default='standard')
    args=parser.parse_args(argv)
    app=QApplication.instance() or QApplication(sys.argv[:1])
    win=AthenaHistoryVisualDialog(args.state)
    win.show()
    return app.exec()

if __name__=='__main__':
    sys.exit(main())
