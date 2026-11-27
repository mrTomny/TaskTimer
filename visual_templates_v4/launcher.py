"""Windows: pythonw.exe -B -m visual_templates_v4.launcher [--editor] [--wide]"""
from __future__ import annotations
import argparse
import sys
from PyQt6.QtWidgets import QApplication
from .window import TemplateManagerPreview, TemplateEditPreview
from .demo_data import DEMO_TEMPLATES


def main(argv=None):
    parser = argparse.ArgumentParser(description='TaskTimer V4 templates — isolated RAM-only visual preview')
    parser.add_argument('--editor', action='store_true', help='Show the separate template editor')
    parser.add_argument('--wide', action='store_true', help='Open manager at 1100x700')
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    if args.editor:
        dlg = TemplateEditPreview(DEMO_TEMPLATES[0])
        dlg.exec()
    else:
        dlg = TemplateManagerPreview()
        if args.wide:
            dlg.resize(1100, 700)
        dlg.exec()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
