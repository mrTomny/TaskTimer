"""Static safety and compatibility tests for approved Exit Choice integration.

GUI interaction, tray operations, and Windows rendering require real Windows.
"""
from __future__ import annotations
import ast
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOST = (ROOT/'unified_v4/modal_host.py').read_text(encoding='utf-8')
SOURCE = (ROOT/'unified_v4/exit_choice_integration.py').read_text(encoding='utf-8')
APPROVED = ROOT/'visual_exit_v4/window.py'
THEME = ROOT/'visual_exit_v4/theme.py'

class ExitChoiceIntegrationContracts(unittest.TestCase):
    def test_syntax(self):
        ast.parse(SOURCE)
        ast.parse(HOST)

    def test_approved_widget_inherited(self):
        self.assertIn('class V4ExitChoiceDialog(ExitVisualPreview):', SOURCE)
        self.assertIn('super().__init__(state)', SOURCE)

    def test_approved_preview_not_modified(self):
        self.assertEqual(hashlib.sha256(APPROVED.read_bytes()).hexdigest(),
                         'dfc397df9790eec351c573ed4dea79b17a88ad6563a058f6f84bdb5d271787c6')
        self.assertEqual(hashlib.sha256(THEME.read_bytes()).hexdigest(),
                         'a3b3d2a27974221b05347db3270b02c1f8aebe747f8c24f57ff12a7bb5135d5c')

    def test_keeps_compact_design(self):
        s=APPROVED.read_text(encoding='utf-8')
        self.assertIn('self.setFixedWidth(424)', s)
        self.assertIn('self.setFixedHeight(276 if self.demo.show_task_warning else 242)', s)
        self.assertIn('V4ChromeCloseButton(', s)

    def test_modal_host_uses_approved_dialog(self):
        self.assertIn('from .exit_choice_integration import V4ExitChoiceDialog', HOST)
        self.assertIn('dialog=V4ExitChoiceDialog(', HOST)
        self.assertNotIn('dialog=V4CloseDialog(', HOST)

    def test_test_mode_gate(self):
        self.assertIn("not dev_root_allowed(root)", SOURCE)
        self.assertIn("getattr(parent, 'is_test_mode', False)", SOURCE)

    def test_no_production_data_writes_in_adapter(self):
        for forbidden in ('save_settings(', 'hide()', 'QApplication.quit(',
                          'sqlite3', 'os.remove(', 'force_quit', 'showMessage('):
            self.assertNotIn(forbidden, SOURCE)

    def test_true_choice_returned_via_dialog(self):
        self.assertIn("self.choice = 'tray'", SOURCE)
        self.assertIn("self.choice = 'quit'", SOURCE)
        self.assertIn("self.choice = 'cancel'", SOURCE)
        self.assertIn('self.accept()', SOURCE)
        self.assertIn('self.reject()', SOURCE)

    def test_x_esc_alt_f4_cancel_by_default(self):
        self.assertIn("self.choice = 'cancel'  # X / Escape / Alt+F4", SOURCE)
        self.assertIn('self.close_button = V4ChromeCloseButton(', APPROVED.read_text('utf-8'))

    def test_tray_availability_preserved(self):
        self.assertIn('if not self.tray_button.isEnabled():',SOURCE)
        self.assertIn('QSystemTrayIcon.isSystemTrayAvailable()', HOST)
        self.assertIn("dialog.choice == 'tray' and tray_ok", HOST)
        self.assertIn('self.tray_icon.showMessage(', HOST)

    def test_cancel_never_sets_force_quit(self):
        self.assertIn("if dialog.choice != 'quit':",HOST)
        self.assertIn('event.ignore()',HOST)
        self.assertLess(HOST.index("if dialog.choice != 'quit':"), HOST.index('self.force_quit=True'))

    def test_full_exit_keeps_existing_services(self):
        self.assertIn('self.force_quit=True', HOST)
        self.assertIn('return super().closeEvent(event)', HOST)
        self.assertIn("getattr(self,'_cloud_exit_backup_completed',False)", HOST)

    def test_true_test_mode_label(self):
        self.assertIn("badge.setText(ui_text('TEST MODE'))", SOURCE)
        self.assertIn("self.status.setText(ui_text('● TEST MODE · выбери действие'))", SOURCE)
        self.assertNotIn("badge.setText('VISUAL DEMO')", SOURCE)

    def test_no_visual_demo_label_on_live_test_dialog(self):
        self.assertIn('Незавершённых задач нет', SOURCE)
        self.assertIn('self.findChild(V4ChromeCloseButton)', SOURCE)

    def test_no_changes_to_legacy(self):
        legacy = (ROOT/'unified_v4/host.py').read_text(encoding='utf-8')
        self.assertIn('class V4Host(QMainWindow):',legacy)
        self.assertIn('def closeEvent(self, event):',legacy)
        self.assertIn('auto_backup = (',legacy)

if __name__ == '__main__': unittest.main()
