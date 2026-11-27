
from unified_v4.runtime import dev_root_allowed
"""Single TEST-only V4 mini-player menu entry; uses user's chosen skin."""
from pathlib import Path
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QSystemTrayIcon


def install_crystal_tray(host):
    from unified_v4.profile_mode import working,check_host
    if working():check_host(host)
    if not working() and (not getattr(host, 'is_test_mode', False)
            or Path(getattr(host, 'app_dir', '')).resolve().name != 'TaskTimer_TestSandbox'
            or not dev_root_allowed(Path(__file__).resolve().parents[1])):
        raise RuntimeError('V4 MiniPlayer tray blocked outside DEV TEST')
    tray = getattr(host, 'tray_icon', None)
    menu = getattr(host, 'tray_menu', None)
    if tray is None or menu is None:
        raise RuntimeError('Existing TaskTimer tray is unavailable')
    if getattr(host, '_crystal_tray_installed', False):
        return
    def launch():
        workspace = getattr(host, '_v4_crystal_workspace', None)
        if workspace is None:
            raise RuntimeError('Unified V4 workspace missing')
        return workspace.launch_mini_player()
    action = QAction('Мини-плеер V4 — открыть', menu)
    first = menu.actions()[0] if menu.actions() else None
    if first is None:
        menu.addAction(action)
        menu.addSeparator()
    else:
        menu.insertAction(first, action)
        menu.insertSeparator(first)
    action.triggered.connect(lambda checked=False: launch())
    action.setEnabled(QSystemTrayIcon.isSystemTrayAvailable())
    host._crystal_tray_actions = (action,)
    host._crystal_tray_installed = True
