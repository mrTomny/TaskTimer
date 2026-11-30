"""Integration smoke: real PyQt6 QMenu/QAction, no live data or network."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    from PyQt6.QtGui import QAction
    from PyQt6.QtWidgets import QWidget, QMenu, QSystemTrayIcon
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from unified_v4.crystal_tray_integration import install_crystal_tray
    QT = True
except ImportError:
    QT = False


@unittest.skipUnless(QT, 'PyQt6 runtime unavailable')
class RealQMenuSmoke(unittest.TestCase):
    def test_insert_actions_before_existing_and_dispatch(self):
        app = ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / 'TaskTimer_TestSandbox'
            profile.mkdir()
            class Host(QWidget):
                is_test_mode = True
                def __init__(self):
                    super().__init__()
                    self.app_dir = str(profile)
                    self.tray_icon = QSystemTrayIcon(self)
                    self.tray_menu = QMenu(self)
            host = Host()
            existing = QAction('Existing task menu', host.tray_menu)
            host.tray_menu.addAction(existing)
            calls = []
            host._v4_crystal_workspace = SimpleNamespace(
                launch_mini_player=lambda: calls.append('launch'))
            try:
                install_crystal_tray(host)
                self.assertEqual(
                    [a.text() for a in host.tray_menu.actions()],
                    ['Мини-плеер V4 — открыть', '', 'Existing task menu'])
                (open_action,) = host._crystal_tray_actions
                self.assertIsInstance(open_action, QAction)
                open_action.setEnabled(True)
                open_action.trigger()
                self.assertEqual(calls, ['launch'])
                install_crystal_tray(host)
                self.assertEqual(len(host.tray_menu.actions()), 3)
                app.processEvents()
            finally:
                host.close()


if __name__ == '__main__':
    unittest.main()
