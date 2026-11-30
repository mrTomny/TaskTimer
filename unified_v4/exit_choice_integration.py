"""Approved compact Exit Choice dialog inside the isolated Unified V4 TEST host.

Only this Qt presentation adapter is new. The existing
UnifiedModalHostMixin.closeEvent still decides whether to cancel,
minimize to tray, or delegate full exit to V4Host.closeEvent.
The standalone visual demo is unchanged.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text

from unified_v4.runtime import dev_root_allowed

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel

from visual_exit_v4.demo_model import ExitDemoState
from visual_exit_v4.window import ExitVisualPreview
from visual_v4_chrome.close_button import V4ChromeCloseButton


class V4ExitChoiceDialog(ExitVisualPreview):
    """Approved 424×276 visual with real *choice*, not duplicated exit logic."""

    def __init__(self, parent, *, tray_available: bool, unfinished: bool):
        # Reuse approved painting, size, badges, and shared V4 close button.
        state = ExitDemoState(
            tray_available=bool(tray_available),
            show_exit_warning=bool(unfinished),
            incomplete_tasks=1 if unfinished else 0,
        )
        super().__init__(state)
        root = Path(__file__).resolve().parents[1]
        from .profile_mode import working,check_host
        if working():check_host(parent)
        if not dev_root_allowed(root) or (not working() and not getattr(parent, 'is_test_mode', False)):
            raise RuntimeError('Exit Choice V4 integration is restricted to TaskTimer-4-DEV TEST.')
        # Parent only after the approved independent widget has been built.
        # Keep it a modal top-level dialog despite QWidget reparenting.
        self.setParent(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Закрытие приложения · TEST MODE'))
        self.choice = 'cancel'  # X / Escape / Alt+F4 always cancel.
        badge = self.findChild(QLabel, 'exitDemoBadge')
        if badge is not None:
            badge.setText(ui_text('TEST MODE'))
        self.status.setText(ui_text('● TEST MODE · выбери действие'))
        self.status.setToolTip('Будет выполнено только выбранное действие в DEV-проекте')
        self.tray_button.setToolTip(ui_text('Свернуть тестовый TaskTimer в системный трей'))
        self.quit_button.setToolTip(ui_text('Закрыть тестовый TaskTimer полностью'))
        self.cancel_button.setToolTip(ui_text('Остаться в тестовом TaskTimer'))
        close_button = self.findChild(V4ChromeCloseButton)
        if close_button is not None:
            close_button.setToolTip('Отмена — оставить TaskTimer открытым')
        if not unfinished:
            for info in self.findChildren(QLabel, 'exitInfoText'):
                if 'демосостояния нет' in info.text():
                    info.setText('●  Незавершённых задач нет')

    def choose(self, action: str):
        """Return choice to the EXISTING host; never act on timers or settings."""
        if action == 'tray':
            if not self.tray_button.isEnabled():
                return
            self.choice = 'tray'
            self.accept()
        elif action == 'quit':
            self.choice = 'quit'
            self.accept()
        elif action == 'cancel':
            self.choice = 'cancel'
            self.reject()
        else:
            raise ValueError(f'Unknown exit choice: {action}')
