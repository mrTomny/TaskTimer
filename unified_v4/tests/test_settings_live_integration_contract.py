"""Source contracts for real TEST settings page without needing Qt on CI."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
UI=(ROOT/'unified_v4/settings_live_integration.py').read_text('utf-8')
WORKSPACE=(ROOT/'unified_v4/workspace.py').read_text('utf-8')
PREVIEW=(ROOT/'visual_settings_v4/window.py').read_text('utf-8')

class SettingsLiveIntegrationContracts(unittest.TestCase):
    def test_embedded_live_only(self):
        self.assertIn("'settings': SettingsLiveV4(main_win)", WORKSPACE)
        self.assertIn("self.screens['settings'].refresh_live_settings()",WORKSPACE)
        self.assertIn('from .settings_live_integration import SettingsLiveV4', WORKSPACE)

    def test_standalone_demo_unchanged(self):
        self.assertIn('class SettingsV4Window(QWidget)',PREVIEW)
        self.assertIn('self.state=DemoState()',PREVIEW)

    def test_actions_only_allowlisted_and_no_fake_controls(self):
        self.assertIn('save_test_setting(self._test_host, key, value)',UI)
        self.assertIn("_s('v4_auto_backup'",UI)
        self.assertIn('CloudBackupActionsV4',UI)
        self.assertIn("_s('athena_local_profile'",UI)
        self.assertIn("_s('sound_type'",UI)
        self.assertIn("_s('tz_offset'",UI)
        self.assertIn('LiveFolderRow',UI)
        self.assertIn("_s('beta_channel'",UI)
        self.assertNotIn("_s('auto_backup'",UI)

    def test_preserves_about_and_export_visual_dialogs(self):
        self.assertIn('self._add_export_period_entry()',UI)
        self.assertIn('self.open_bug_report_visual',UI)

    def test_brand_and_density_unchanged(self):
        self.assertNotIn('setMinimumSize(',UI)
        self.assertNotIn('setFixedWidth(',UI)
        self.assertIn('super().__init__(\'compact\')',UI)

    def test_read_refresh_on_route_and_save(self):
        self.assertIn('read_test_settings(self._test_host)',UI)
        self.assertIn('self._refresh_rows()',UI)

if __name__=='__main__':unittest.main()
