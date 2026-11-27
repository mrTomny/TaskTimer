"""Approved Obsidian Copper styling for the existing Unified V4 TEST tray.

The menu is still created by V4Host.setup_tray_icon, so its existing
restore_window/quit_app actions and native double-click behavior are unchanged.
No global stylesheet, new tray icon, or production TaskTimer files are touched.
"""
from __future__ import annotations

from visual_tray_v4.theme import TRAY_MENU_STYLE


def apply_approved_tray_menu_style(host) -> bool:
    """Scope approved QMenu QSS to the existing TEST host tray menu."""
    menu = getattr(host, 'tray_menu', None)
    icon = getattr(host, 'tray_icon', None)
    if menu is None or icon is None:
        return False
    menu.setObjectName('trayV4Menu')
    menu.setStyleSheet(TRAY_MENU_STYLE)
    return True
