"""TEST-only entry to the approved Athena history visual dialog in Unified V4.

Does not load or persist chat history. The standalone preview and Athena model
remain unmodified; the extra button exists only in the embedded Unified page.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QPushButton


def install_athena_history_entry(athena_page, main_window):
    """Add one compact entry beside the already approved Athena demo list."""
    if not dev_root_allowed(Path(__file__).resolve().parents[1]):
        raise RuntimeError('Athena history integration is permitted only in TaskTimer-4-DEV')

    existing = getattr(athena_page, '_history_preview_button', None)
    if existing is not None:
        return existing

    list_layout = athena_page.sidebar.layout()
    position = list_layout.indexOf(athena_page.thread_list)
    if position < 0:
        raise RuntimeError('Approved Athena conversation sidebar layout has changed')

    button = QPushButton('История · ДЕМО', athena_page.sidebar)
    button.setObjectName('chip')  # Existing scoped V4 Athena button styling.
    button.setObjectName('chip')
    button.setFixedHeight(29)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setAutoDefault(False)
    button.setToolTip('Открыть утверждённое окно истории. Только вымышленные сообщения; реальные данные не читаются.')
    button.setAccessibleName('Открыть демонстрационную историю диалогов Хроны')

    def show_history(_checked=False):
        current = getattr(athena_page, '_history_preview_dialog', None)
        if current is not None and current.isVisible():
            current.raise_()
            current.activateWindow()
            return
        # Import lazily: no new model, repository, service, or background task.
        from visual_athena_history_v4.window import AthenaHistoryVisualDialog
        dialog = AthenaHistoryVisualDialog(state='standard', parent=main_window)
        athena_page._history_preview_dialog = dialog
        try:
            dialog.exec()
        finally:
            athena_page._history_preview_dialog = None
            dialog.deleteLater()

    button.clicked.connect(show_history)
    list_layout.insertWidget(position, button)
    athena_page._history_preview_button = button
    return button
