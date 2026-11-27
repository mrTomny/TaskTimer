"""Safe, RAM-only Windows PyQt6 preview of V4 secondary dialogs and popup.

Examples:
  python -B -m unified_v4.secondary_preview date
  python -B -m unified_v4.secondary_preview reschedule
  python -B -m unified_v4.secondary_preview menu

No TaskTimer host, repository or application settings are opened here.
"""
from __future__ import annotations
import sys
from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QLabel, QWidget, QPushButton
from .secondary_ui import V4DatePickerDialog, V4RescheduleDialog, make_v4_menu


def main():
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else 'date'
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    if mode == 'date':
        V4DatePickerDialog(current_date_text='05.11.2026').exec()
    elif mode == 'reschedule':
        V4RescheduleDialog(current_date='06.11.2026', current_time='17:52').exec()
    elif mode == 'menu':
        window = QWidget()
        window.resize(325, 135)
        window.setWindowTitle('TaskTimer V4 — меню (демо)')
        window.setStyleSheet('QWidget {background:#11131B;color:#F4F1F3;font:12px "Segoe UI";}')
        layout = QVBoxLayout(window)
        layout.addWidget(QLabel('Проверка меню V4 без изменения задач'))
        button = QPushButton('⋯  Дополнительные действия')
        layout.addWidget(button)
        def open_menu():
            menu = make_v4_menu(button)
            menu.addAction('Редактировать задачу')
            menu.addAction('Взять в работу')
            menu.addAction('Добавить пункт чек-листа')
            menu.exec(button.mapToGlobal(QPoint(0, button.height() + 4)))
        button.clicked.connect(open_menu)
        window.show()
        QTimer.singleShot(200, button.click)
        app.exec()
    else:
        raise SystemExit('Expected date, reschedule or menu')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
