
from unified_v4.runtime import dev_root_allowed
"""Isolated V4 notification smoke test: no TaskTimer DB, timer or actions."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from PyQt6.QtWidgets import QApplication, QWidget
from .deadline_toast_integration import V4DeadlineToastDialog


def main():
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('Smoke test is allowed only in TaskTimer-4-DEV')
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    parent.is_test_mode = True
    parent.tz_offset = 3
    task = SimpleNamespace(
        client='ТЕСТОВЫЙ КЛИЕНТ',
        task='Проверка видимости уведомления V4',
        deadline=(datetime.now(timezone(timedelta(hours=3))) -
                  timedelta(minutes=2)).replace(tzinfo=None),
    )
    dialog = V4DeadlineToastDialog(task, parent)
    dialog.setWindowTitle('TaskTimer 4.0 — ТЕСТ отображения уведомления')
    dialog.exec()  # No AppController, no event bus, no DB, no sound.
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
