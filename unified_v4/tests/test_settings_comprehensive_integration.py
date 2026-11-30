"""Non-GUI regression checks for safe restoration of real legacy controls."""
import ast
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unified_v4 import settings_live_access as access

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / 'unified_v4/host.py'
UI = ROOT / 'unified_v4/settings_live_integration.py'


class SettingsComprehensiveIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = Path(self.temp.name) / 'TaskTimer_TestSandbox'
        self.profile.mkdir()
        self.screenshot_root = self.profile / 'screenshots'
        self.screenshot_root.mkdir()
        self.target = self.profile / 'settings_test.json'
        self.host = SimpleNamespace(test_screenshots_dir=str(self.screenshot_root), screenshots_dir=str(self.screenshot_root))
        guard = patch.object(access, 'check_test_settings_access', return_value=self.target)
        guard.start()
        self.addCleanup(guard.stop)

    def test_screenshot_choice_within_sandbox_and_persistence(self):
        nested = self.screenshot_root / 'Saved'
        nested.mkdir()
        self.target.write_text(json.dumps({'unknown': 'untouched'}), encoding='utf-8')
        access.save_test_setting(self.host, 'screenshots_dir', str(nested))
        data = json.loads(self.target.read_text('utf-8'))
        self.assertEqual(data['screenshots_dir'], str(nested.resolve()))
        self.assertEqual(data['unknown'], 'untouched')
        self.assertEqual(self.host.screenshots_dir, str(nested.resolve()))

    def test_explicit_external_screenshot_folder_and_working_profile_guard(self):
        outside=Path(self.temp.name)/'Chosen screenshots';outside.mkdir()
        access.save_test_setting(self.host,'screenshots_dir',str(outside))
        self.assertEqual(self.host.screenshots_dir,str(outside.resolve()))
        working=Path(self.temp.name)/'TaskTimer';working.mkdir()
        with patch.dict(os.environ,{'APPDATA':self.temp.name}):
            for path in (working,self.profile,Path(self.temp.name)):
                with self.subTest(path=path),self.assertRaises(access.SettingsAccessError):
                    access.save_test_setting(self.host,'screenshots_dir',str(path))

    def test_beta_channel_and_timezones_are_existing_fields(self):
        access.save_test_setting(self.host, 'beta_channel', True)
        access.save_test_setting(self.host, 'tz_offset', -12)
        access.save_test_setting(self.host, 'athena_local_profile', 'lite')
        access.save_test_setting(self.host, 'sound_type', 'preset_bell')
        actual=json.loads(self.target.read_text('utf-8'))
        self.assertEqual(actual, {'beta_channel':True,'tz_offset':-12,
                                  'athena_local_profile':'lite','sound_type':'preset_bell'})
        for key, value in (('beta_channel',1),('tz_offset',17),
                           ('athena_local_profile','untrusted-model'),
                           ('sound_type','/tmp/script.sh')):
            with self.subTest(key=key), self.assertRaises((ValueError, access.SettingsAccessError)):
                access.save_test_setting(self.host,key,value)

    def test_core_load_and_save_confine_screenshot_paths(self):
        # Execute JUST the pure function AST, not the QMainWindow imports / startup.
        tree = ast.parse(CORE.read_text('utf-8'), str(CORE))
        func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and
                    n.name == 'verified_test_screenshot_folder')
        module = ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[]))
        ns = {'os':os}
        exec(compile(module, str(CORE), 'exec'), ns)
        verify=ns['verified_test_screenshot_folder']
        self.assertEqual(verify(str(self.screenshot_root), str(self.screenshot_root)), str(self.screenshot_root.resolve()))
        child=self.screenshot_root/'child';child.mkdir()
        self.assertEqual(verify(str(self.screenshot_root),str(child)),str(child.resolve()))
        self.assertEqual(verify(str(self.screenshot_root),str(self.profile)),str(self.screenshot_root.resolve()))
        code=CORE.read_text('utf-8')
        self.assertIn('verified_test_screenshot_folder(\n                self.test_screenshots_dir', code)
        self.assertIn('verified_test_screenshot_folder(\n                self.test_screenshots_dir, getattr(self, "screenshots_dir", "")',code)

    def test_real_settings_actions_without_legacy_controls(self):
        source=UI.read_text('utf-8')
        for item in ('LiveChoiceRow','LiveFolderRow',"_s('tz_offset'", "_s('sound_type'", "_s('athena_local_profile'", "_s('beta_channel'", "_s('v4_auto_backup'",'ModelSetupV4','ReleaseSettingsV4','CloudBackupActionsV4'):
            self.assertIn(item,source)
        self.assertNotIn('LiveActionRow',source)
        self.assertNotIn("_s('mini_player_style'",source)
        self.assertNotIn("_s('mini_player_opacity_percent'",source)
        self.assertNotIn('combo_theme',source)
        self.assertNotIn('combo_ui_mode',source)
        self.assertNotIn('WebDAV',source)

if __name__=='__main__':
    unittest.main()
