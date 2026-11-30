"""Approved Bug Report window accessible from Unified V4 TEST Settings.

VISUAL ONLY: no clipboard, browser, GitHub calls, real system collection or
writes. The original TaskTimer BugReportDialog and its GitHub action are left
untouched. The standalone BugReport preview also stays byte-for-byte intact.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout

from visual_settings_v4.window import SettingsV4Window
from visual_settings_v4.widgets import label
from visual_bugreport_v4.window import BugReportVisualPreview
from visual_export_period_v4.window import ExportPeriodVisualPreview


def _assert_dev_test():
    if not dev_root_allowed(Path(__file__).resolve().parents[1]):
        raise RuntimeError('Bug Report visual integration requires TaskTimer-4-DEV.')
    from tabs.utils import get_app_dir
    from .profile_mode import working,check_directory
    if working():check_directory(get_app_dir());return
    if Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox':
        raise RuntimeError('Unsafe profile; Bug Report V4 demo blocked.')


class V4BugReportSettings(SettingsV4Window):
    """Approved settings screen plus an unobtrusive TEST-only About action."""

    def _refresh_rows(self):
        super()._refresh_rows()
        if self.category == 'data':
            self._add_export_period_entry()
            return
        if self.category != 'about':
            return

        entry = QFrame()
        entry.setObjectName('hint')  # Existing approved settings token.
        row = QHBoxLayout(entry)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)
        description = QVBoxLayout()
        description.setSpacing(4)
        description.addWidget(label('СООБЩЕНИЕ ОБ ОШИБКЕ', 'eyebrow'))
        description.addWidget(label('Предпросмотр формы отчёта · ничего не отправляется', 'muted', True))
        row.addLayout(description, 1)

        self.bug_report_button = QPushButton('Открыть · ДЕМО')
        self.bug_report_button.setObjectName('primary')
        self.bug_report_button.setMinimumHeight(34)
        self.bug_report_button.setToolTip('Открыть утверждённое визуальное окно без GitHub и буфера обмена')
        self.bug_report_button.clicked.connect(self.open_bug_report_visual)
        row.addWidget(self.bug_report_button)

        # Insert above existing stretch without reordering or repainting
        # any of the approved Settings V4 cards.
        self.scroll_col.insertWidget(max(0, self.scroll_col.count() - 1), entry)

    def open_bug_report_visual(self):
        # The launcher already verifies isolation, but re-check for a dialog
        # invoked from another host or a future altered startup path.
        _assert_dev_test()
        dialog = BugReportVisualPreview()
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self._active_bug_report = dialog
        try:
            dialog.exec()
        finally:
            self._active_bug_report = None
            dialog.deleteLater()

    def _add_export_period_entry(self):
        """One approved, RAM-only export-period action in the existing Data section."""
        entry = QFrame()
        entry.setObjectName('hint')
        row = QHBoxLayout(entry)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)
        description = QVBoxLayout()
        description.setSpacing(4)
        description.addWidget(label('ПЕРИОД ВЫГРУЗКИ', 'eyebrow'))
        description.addWidget(label('Выбор дат для отчёта · только визуальная демонстрация', 'muted', True))
        row.addLayout(description, 1)

        self.export_period_button = QPushButton('Выбрать период · ДЕМО')
        self.export_period_button.setObjectName('primary')
        self.export_period_button.setMinimumHeight(34)
        self.export_period_button.setToolTip('Открыть утверждённое окно без экспорта и создания файлов')
        self.export_period_button.clicked.connect(self.open_export_period_visual)
        row.addWidget(self.export_period_button)
        # Append before the original stretch. Other approved Settings cards stay untouched.
        self.scroll_col.insertWidget(max(0, self.scroll_col.count() - 1), entry)

    def open_export_period_visual(self):
        """Visual-only dialog. Does not call TaskTimer.export_tasks or touch the filesystem."""
        _assert_dev_test()
        dialog = ExportPeriodVisualPreview()
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self._active_export_period = dialog
        try:
            dialog.exec()
        finally:
            self._active_export_period = None
            dialog.deleteLater()
