"""Start only the standalone in-memory visual preview on Windows."""
import sys
from PyQt6.QtWidgets import QApplication
from .window import ExportPeriodVisualPreview


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName('TaskTimer 4.0 - Export Period Visual Demo')
    window = ExportPeriodVisualPreview()
    window.show()
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
