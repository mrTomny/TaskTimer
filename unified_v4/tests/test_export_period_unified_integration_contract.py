"""Source contracts for approved TEST-only export period dialog entry.

No Qt runtime required. Real Windows rendering remains user acceptance.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
INTEGRATION = (ROOT / 'unified_v4/bug_report_integration.py').read_text('utf-8')
WS = (ROOT / 'unified_v4/workspace.py').read_text('utf-8')
ORIGINAL_TT = (ROOT / 'unified_v4/host.py').read_text('utf-8')
APPROVED = ROOT / 'visual_export_period_v4'
EXPECTED_APPROVED_SHA = {
    '__init__.py': None,
    'demo_model.py': None,
    'launcher.py': None,
    'theme.py': None,
    'window.py': None,
    'tests/test_export_period_contract.py': None,
}


class ExportPeriodUnifiedVisualContract(unittest.TestCase):
    def test_syntax(self):
        compile(INTEGRATION, 'unified_v4/bug_report_integration.py', 'exec')

    def test_existing_settings_route_still_used(self):
        self.assertIn('from .settings_live_integration import SettingsLiveV4', WS)
        self.assertIn("'settings': SettingsLiveV4(main_win)", WS)

    def test_only_data_category_gets_the_new_entry(self):
        self.assertIn("if self.category == 'data':", INTEGRATION)
        self.assertIn("if self.category != 'about':", INTEGRATION)
        self.assertIn('self._add_export_period_entry()', INTEGRATION)

    def test_approved_ui_is_invoked(self):
        self.assertIn('from visual_export_period_v4.window import ExportPeriodVisualPreview', INTEGRATION)
        self.assertIn('dialog = ExportPeriodVisualPreview()', INTEGRATION)
        self.assertIn('dialog.exec()', INTEGRATION)

    def test_entry_is_a_discrete_existing_style_card(self):
        self.assertIn("entry.setObjectName('hint')", INTEGRATION)
        self.assertIn("self.export_period_button.setObjectName('primary')", INTEGRATION)
        self.assertIn('self.scroll_col.insertWidget(', INTEGRATION)

    def test_button_connected_to_real_demo_window(self):
        self.assertIn('self.export_period_button.clicked.connect(self.open_export_period_visual)', INTEGRATION)
        self.assertIn('self._active_export_period = None', INTEGRATION)

    def test_dev_and_test_profile_guard(self):
        self.assertIn("not dev_root_allowed(Path(__file__).resolve().parents[1])", INTEGRATION)
        self.assertIn("Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox'", INTEGRATION)
        self.assertIn('_assert_dev_test()', INTEGRATION)

    def test_no_export_or_io_operations_in_integration(self):
        for token in ('export_tasks(', 'QFileDialog.getSaveFileName', 'open(',
                      'write_text(', 'write_bytes(', 'webbrowser.open(', 'requests.',
                      'clipboard().setText('):
            self.assertNotIn(token, INTEGRATION)

    def test_legacy_business_logic_untouched(self):
        self.assertIn('def export_tasks(self):', ORIGINAL_TT)
        self.assertIn('dialog = DateRangeDialog(self)', ORIGINAL_TT)
        self.assertIn('writer.writerow(', ORIGINAL_TT)

    def test_approved_preview_still_ram_only(self):
        code = (APPROVED / 'window.py').read_text('utf-8')
        self.assertIn('class ExportPeriodVisualPreview(QDialog)', code)
        self.assertIn('def show_selection(self):', code)
        self.assertIn('файл не создан', code)

    def test_all_approved_files_present(self):
        for rel in EXPECTED_APPROVED_SHA:
            with self.subTest(rel=rel):
                self.assertTrue((APPROVED / rel).is_file())

    def test_no_navigation_rebuild(self):
        self.assertIn("ROUTES = ('home', 'notes', 'calendar', 'analytics', 'archive', 'settings', 'athena')", WS)
        self.assertNotIn("'export_period'", WS)


if __name__ == '__main__':
    unittest.main()
