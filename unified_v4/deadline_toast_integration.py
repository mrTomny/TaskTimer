"""Approved deadline toast V4 presentation connected to existing TEST host.

Preserves all existing actions, notification sound stop and scheduler in
UnifiedModalHostMixin.show_timer_expired_toast.  The approved standalone visual
preview remains unchanged; this is a thin QT adapter with real data.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from .profile_mode import ui_text

from datetime import datetime, timedelta, timezone
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication, QLabel

from visual_deadline_toast_v4.window import DeadlineToastPreview, ToastTitleBar
from visual_deadline_toast_v4.demo_model import DeadlineDemoState, ACTION_CODES


class V4DeadlineToastDialog(DeadlineToastPreview):
    """Return original result codes to existing TaskTimer event handlers."""

    def __init__(self, task, parent):
        root = Path(__file__).resolve().parents[1]
        from .profile_mode import working,check_host
        if working():check_host(parent)
        if not dev_root_allowed(root) or (not working() and not getattr(parent, 'is_test_mode', False)):
            raise RuntimeError('Deadline Toast integration is DEV TEST-only.')
        deadline = getattr(task, 'deadline', None)
        if not isinstance(deadline, datetime):
            raise ValueError('Task has no valid deadline; refusing fake deadline.')
        offset = float(getattr(parent, 'tz_offset', 3))
        local_timezone = timezone(timedelta(hours=offset))
        if deadline.tzinfo is None:
            deadline_local = deadline.replace(tzinfo=local_timezone)
        else:
            deadline_local = deadline.astimezone(local_timezone)
        current = datetime.now(local_timezone)
        overdue_minutes = max(0, int((current - deadline_local).total_seconds() // 60))
        state = DeadlineDemoState(
            client=str(getattr(task, 'client', '') or 'Без клиента'),
            title=str(getattr(task, 'task', '') or 'Без названия'),
            due=deadline_local.strftime('%d.%m.%Y · %H:%M'),
            overdue_minutes=overdue_minutes,
        )
        super().__init__(state)
        # The original CustomToast is a topmost tool popup. Without these Qt
        # flags the new dialog may open *behind* 1C/other foreground windows.
        self.setParent(parent, (Qt.WindowType.Tool |
                                Qt.WindowType.FramelessWindowHint |
                                Qt.WindowType.WindowStaysOnTopHint))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        screen = (QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen())
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.right() - self.width() - 17,
                      area.bottom() - self.height() - 17)
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Срок задачи истёк · TEST MODE'))
        badge = self.findChild(QLabel, 'toastBadge')
        if badge is not None:
            badge.setText(ui_text('TEST MODE'))
        self.status.setText(ui_text('● TEST MODE · выбери действие'))
        titlebar = self.findChild(ToastTitleBar)
        if titlebar is not None:
            titlebar.close_button.setToolTip('Закрыть уведомление')
        self.status.setToolTip(ui_text('Будет использован действующий обработчик TaskTimer TEST'))
        self._expiry_timer = QTimer(self)
        self._expiry_timer.setSingleShot(True)
        self._expiry_timer.timeout.connect(self.reject)
        self.finished.connect(self._expiry_timer.stop)
        self._expiry_timer.start(15 * 60 * 1000)

    def demo_action(self, name: str) -> None:
        """Existing preview buttons call this virtual hook; dispatch only result."""
        if name not in ACTION_CODES:
            raise ValueError(f'Unknown deadline notification action: {name}')
        # Never perform task mutations or stop audio inside the view itself.
        # The existing UnifiedModalHostMixin handles action codes and audio.
        self.done(ACTION_CODES[name])

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
