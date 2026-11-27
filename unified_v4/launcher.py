"""Launch one unified V4 window on existing TaskTimer TEST services.

From DEV root:
  .venv-v4-visual\\Scripts\\python.exe -B -u -m unified_v4.launcher

The main screen, notes, archive, calendar and analytics use isolated TEST services;
Settings reads and safely writes verified TEST settings; embedded Athena shares the TEST mini chat.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
import sys
from pathlib import Path


def _run():
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('Unified V4 can launch only from TaskTimer-4-DEV root.')
    if '--v4' in sys.argv:
        raise RuntimeError('Do not pass legacy --v4 to unified launcher.')
    from .profile_mode import selected
    spec=selected()
    from .stability_preflight import ensure_profile_ready
    from .work_startup import check_other_working_instance,ensure_first_work_backup
    check_other_working_instance();ensure_first_work_backup()
    ensure_profile_ready(spec)
    # Apply a verified profile-local staged restore before importing TaskTimer/SQLite services.
    from .backup_live_access import apply_pending_test_restore
    from .full_backup import apply_pending
    full_restored = apply_pending()
    restored = apply_pending_test_restore() or full_restored
    if restored:
        print('[V4 Backup] TEST-профиль восстановлен до открытия базы; safety copy сохранена.', flush=True)
    from .stability_preflight import ensure_test_profile_ready, _expected_test_profile
    profile = spec.directory
    ensure_profile_ready(spec)
    from tabs.utils import get_app_dir
    profile = Path(get_app_dir()).resolve()
    if profile != spec.directory.resolve():
        raise RuntimeError(f'Unsafe TaskTimer profile; launch blocked: {profile}')

    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication
    if sys.platform == 'win32':
        # Per-process Windows shell identity for taskbar grouping, not a registry edit.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                'TOMNYLABS.TaskTimer.V4.DEV')
        except (AttributeError, OSError):
            pass  # The window and tray icons still work without a shell AppID.
    from tabs.events import register_workspace, REGISTERED_WORKSPACES
    from .host import V4Host
    from .workspace import UnifiedWorkspaceV4
    from .modal_host import UnifiedModalHostMixin
    from .calculator_integration import open_visual_calculator
    from .tray_menu_integration import apply_approved_tray_menu_style

    class V4DialogHost(UnifiedModalHostMixin, V4Host):
        """Isolated V4 TEST host: approved visuals, original TaskTimer core."""
        def open_calculator(self):
            return open_visual_calculator(self)

        def save_settings(self):
            # The legacy save() writes a fresh JSON dict and drops unknown V4
            # keys. Preserve the TEST-only choice across hide/show and restart.
            # During early host construction settings_service may not yet exist.
            service = getattr(self, 'settings_service', None)
            if service is None:
                return super().save_settings()
            from .settings_live_access import save_test_setting
            chosen = service.load().get('v4_mini_player_kind', 'crystal')
            result = super().save_settings()
            if chosen in ('crystal', 'athena'):
                save_test_setting(self, 'v4_mini_player_kind', chosen)
            return result

        def setup_tray_icon(self):
            # Keep the original actions, signals, and Windows tray lifecycle.
            result = super().setup_tray_icon()
            apply_approved_tray_menu_style(self)
            return result

        def apply_theme(self):
            # The base class resets tray QSS whenever its theme changes.
            result = super().apply_theme()
            apply_approved_tray_menu_style(self)
            return result

    # The registry is a shared compatibility contract; only V4 is registered.
    REGISTERED_WORKSPACES.clear()
    register_workspace('TaskTimer 4.0 · Unified', UnifiedWorkspaceV4)
    idx = next(i for i, entry in enumerate(REGISTERED_WORKSPACES)
               if entry['class'] is UnifiedWorkspaceV4)
    # Never construct an obsolete UI, regardless of the saved profile index.
    V4DialogHost.initial_workspace_index = idx
    app = QApplication.instance() or QApplication(sys.argv)
    # The copper/violet folded mark is shared by the native V4 surfaces.
    # Brand assets live in this DEV installation, independently of user data.
    icon_path = root / 'unified_v4' / 'assets' / 'TaskTimer4.ico'
    if not icon_path.is_file():
        raise RuntimeError(f'Missing approved TaskTimer V4 icon: {icon_path}')
    approved_icon = QIcon(str(icon_path))
    if approved_icon.isNull():
        raise RuntimeError(f'Could not load TaskTimer V4 icon: {icon_path}')
    app.setWindowIcon(approved_icon)
    app.setStyle('Fusion')
    from .combo_popup_guard import install_combo_popup_guard
    install_combo_popup_guard(app)
    app.setQuitOnLastWindowClosed(False)  # Existing tray handles full exit.
    win = V4DialogHost()
    win.controller.allow_parallel = True
    win.load_workspace_by_index(idx)
    # Crystal's independent tray controls exist only in Unified V4 TEST.
    from .crystal_tray_integration import install_crystal_tray
    install_crystal_tray(win)
    win.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
    win.setWindowTitle('TaskTimer 4.0 — '+('TEST MODE' if spec.test else 'Рабочий профиль'))
    win.setWindowIcon(approved_icon)
    # Only the isolated TEST host's tray icon is changed; no production resources.
    tray_icon = getattr(win, 'tray_icon', None)
    if tray_icon is not None:
        tray_icon.setIcon(approved_icon)
    win.setMinimumSize(920, 640)
    wide = '--wide' in sys.argv
    win.resize(1672, 941) if wide else win.resize(1100, 720)
    # Clip the native frameless window to the same 14 px silhouette as V4.
    # QSS border-radius on a child does not clip the parent window itself.
    from .window_corner_clip import install_window_corner_clip
    install_window_corner_clip(win)
    win.show()
    app._v4_main_window = win
    from .automatic_backup import AutomaticBackup
    win._v4_automatic_backup = AutomaticBackup(win)
    from .athena_reminders_ui import AthenaReminderDelivery
    win._v4_reminders = AthenaReminderDelivery(win)
    from .auto_updates import updates
    updates(win).start()
    app.aboutToQuit.connect(win.controller.shutdown)
    if '--smoke-test' in sys.argv:
        def finish_smoke():
            win.force_quit = True
            win.show_exit_warning = False
            win.close()
            app.quit()
        QTimer.singleShot(1200, finish_smoke)
    if '--screenshot' in sys.argv:
        # Only on explicit request, only under the isolated DEV backup folder.
        output = root / '.patch-backups' / 'TaskTimer 4.0 - Unified Workspace TEST' / 'screenshots'
        output.mkdir(parents=True, exist_ok=True)
        target = output / ('Unified-Wide-REAL-PyQt6.png' if wide else 'Unified-Compact-REAL-PyQt6.png')
        def capture():
            saved = win.grab().save(str(target), 'PNG')
            print(f'[UNIFIED V4] Screenshot: {target if saved else "FAILED"}', flush=True)
        QTimer.singleShot(900, capture)
    print(f'[UNIFIED V4] Profile {spec.kind}: {profile}', flush=True)
    if spec.test:
        print('[UNIFIED V4] Calendar/Archive/Analytics: LIVE TEST read-only; Settings: TEST selective edit; Chrona: shared TEST conversation', flush=True)
    else:print('[UNIFIED V4] WORK profile; existing TaskTimer data and shared local Chrona',flush=True)
    exit_code = app.exec()
    return exit_code


def main():
    from .profile_mode import launch_session
    from .runtime import test_profile_lock
    with launch_session():
        with test_profile_lock():
            result = _run()
    return result


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)
