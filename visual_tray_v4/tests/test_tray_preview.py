"""Offline contract tests; no QApplication or live TaskTimer is required."""
import unittest
from pathlib import Path
from visual_tray_v4.demo_model import ACTIONS, build_actions, demo_response
from visual_tray_v4.theme import WINDOW_STYLE, TRAY_MENU_STYLE

ROOT = Path(__file__).resolve().parents[1]
WINDOW = (ROOT / 'window.py').read_text(encoding='utf-8')
LAUNCHER = (ROOT / 'launcher.py').read_text(encoding='utf-8')

class TestTrayPreview(unittest.TestCase):
    def test_original_tray_action_count(self): self.assertEqual(len(ACTIONS), 2)
    def test_original_labels(self): self.assertEqual([x[1] for x in ACTIONS], ['Развернуть окно', 'Выход (Ctrl+Q)'])
    def test_action_is_immutable(self): self.assertTrue(build_actions()[0].__dataclass_params__.frozen)
    def test_restore_feedback(self): self.assertIn('не изменён', demo_response('restore'))
    def test_quit_feedback(self): self.assertIn('не закрывается', demo_response('quit'))
    def test_unknown_rejected(self):
        with self.assertRaises(ValueError): demo_response('launch_real_tasktimer')
    def test_is_standalone(self): self.assertIn('class TrayMenuVisualPreview(QDialog)', WINDOW)
    def test_menu_uses_qmenu(self): self.assertIn('self.menu = QMenu(self)', WINDOW)
    def test_exact_actions_routed(self): self.assertIn('for item in build_actions()', WINDOW)
    def test_no_replacement_of_live_tray(self): self.assertNotIn('GuildDashboard(', WINDOW)
    def test_no_real_app_exit_handler(self): self.assertNotIn('self.quit_app(', WINDOW)
    def test_no_real_app_restore_handler(self): self.assertNotIn('self.restore_window(', WINDOW)
    def test_no_app_quit(self): self.assertNotIn('QApplication.quit(', WINDOW)
    def test_no_task_database(self):
        for token in ('settings_service.save(', 'task_repo.', 'action_complete_task', 'QFileDialog'):
            self.assertNotIn(token, WINDOW)
    def test_safe_demo_tray_icon(self): self.assertIn('QSystemTrayIcon(self.icon, self)', WINDOW)
    def test_unset_context_menu_on_close(self): self.assertIn('self.tray_icon.setContextMenu(None)', WINDOW)
    def test_menu_style_selector(self): self.assertIn('QMenu#trayV4Menu', TRAY_MENU_STYLE)
    def test_menu_selected_state(self): self.assertIn('QMenu#trayV4Menu::item:selected', TRAY_MENU_STYLE)
    def test_colors(self): self.assertIn('#704630', TRAY_MENU_STYLE)
    def test_approved_mark(self): self.assertIn('approved_mark.png', WINDOW)
    def test_approved_ico(self): self.assertIn('TaskTimer4.ico', WINDOW)
    def test_approved_close(self): self.assertIn('V4ChromeCloseButton', WINDOW)
    def test_no_global_qss(self): self.assertNotIn('QApplication.setStyleSheet', WINDOW)
    def test_no_tray_fallback(self): self.assertIn('isSystemTrayAvailable()', WINDOW)
    def test_visual_launcher(self): self.assertIn('--no-tray', LAUNCHER)
    def test_window_palette(self): self.assertIn('trayPreviewShell', WINDOW_STYLE)

if __name__ == '__main__': unittest.main()
