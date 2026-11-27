"""Approved TaskTimer V4 system message chrome for existing TEST-only alerts.

Only presentation is replaced. This module has no controller, scheduler, storage
or network access, and does not replace application-wide QMessageBox behavior.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QLabel

from visual_system_messages_v4.demo_model import DemoMessage, MESSAGES, copyable_text
from visual_system_messages_v4.window import SystemMessagesVisualPreview


class V4LiveSystemMessage(SystemMessagesVisualPreview):
    """Reuse approved visual preview with real read-only message content."""

    def __init__(self, parent, kind: str, title: str, message: str, details: str = ''):
        if kind not in ('info', 'warning', 'error'):
            raise ValueError(f'Invalid system message kind: {kind}')
        super().__init__(kind)
        if parent is not None:
            # Keep the original frameless V4 dialog but make it owned by the
            # active Unified workspace. exec() remains modal for warnings.
            self.setParent(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(f'TaskTimer 4.0 - {title}')
        original = MESSAGES[kind]
        self.demo = DemoMessage(
            kind=kind, heading=original.heading, title=str(title),
            text=str(message), details=str(details),
            accent=original.accent, symbol=original.symbol,
        )
        self.title.setText(self.demo.title)
        self.text.setText(self.demo.text)
        self.text.setToolTip(self.demo.text)
        self.details.setPlainText(self.demo.details)
        self.details.hide()
        self.detail_button.setVisible(bool(self.demo.details))
        self.copy_button.setVisible(bool(self.demo.details))
        # A live message has one kind. Demo tabs are not actionable and their
        # demo banner must not appear in a message about a real operation.
        for tab in self.tabs.values():
            tab.hide()
        self.findChild(QLabel, 'messageHeading').setText(original.heading.capitalize())
        self.findChild(QLabel, 'messageSubheading').setText('Системное сообщение TaskTimer')
        self.findChild(QLabel, 'messageBadge').setText(ui_text('TEST MODE'))
        self.status.setText(ui_text('● TEST MODE · сообщение приложения'))
        self._adjust_height()

    def copy_synthetic_error(self):
        """Override preview copy action; copy only on the user button click."""
        if self.demo.details:
            QApplication.clipboard().setText(copyable_text(self.demo))
            self.status.setText(ui_text('● TEST MODE · сообщение скопировано'))


def show_v4_message(parent, kind: str, title: str, text: str, details: str = '') -> None:
    """Block until acknowledgment, just like QMessageBox.information/warning."""
    dialog = V4LiveSystemMessage(parent, kind, title, text, details)
    dialog.exec()


def show_v4_information(parent, title: str, text: str) -> None:
    show_v4_message(parent, 'info', title, text)


def show_v4_warning(parent, title: str, text: str) -> None:
    show_v4_message(parent, 'warning', title, text)


def show_v4_error(parent, title: str, text: str, details: str = '') -> None:
    show_v4_message(parent, 'error', title, text, details)
