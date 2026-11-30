"""Run independently: pythonw.exe -B -m visual_calculator_v4.launcher"""
from __future__ import annotations
import sys
from PyQt6.QtWidgets import QApplication
from .window import CalculatorVisualPreview


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    window = CalculatorVisualPreview()
    window.exec()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
