"""Real JSON settings updater contracts, without Qt, production DB or profiles."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unified_v4 import settings_live_access as access


class SettingsLiveAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'settings_test.json'
        self.host = SimpleNamespace()
        self.guard = patch.object(access, 'check_test_settings_access', return_value=self.path)
        self.guard.start()
        self.addCleanup(self.guard.stop)

    def test_atomic_one_field_preserves_all_unknown_and_sensitive_values(self):
        original = {'show_exit_warning': True, 'supabase_key': 'PRIVATE_SECRET',
                    'webdav_pass': 'PRIVATE_PASS', 'custom_app_flag': {'a': [1,2]},
                    'volume_level': 15}
        self.path.write_text(json.dumps(original), encoding='utf-8')
        access.save_test_setting(self.host, 'volume_level', 42)
        loaded=json.loads(self.path.read_text('utf-8'))
        self.assertEqual(loaded['volume_level'], 42)
        for key in ('supabase_key','webdav_pass','custom_app_flag','show_exit_warning'):
            self.assertEqual(loaded[key],original[key])
        self.assertEqual(self.host.volume_level, 42)
        self.assertFalse(list(self.path.parent.glob('.tt4-settings-*.tmp')))

    def test_actual_known_fields(self):
        access.save_test_setting(self.host, 'mini_player_style', 'Песочные часы')
        access.save_test_setting(self.host, 'mini_player_opacity_percent', 60)
        access.save_test_setting(self.host, 'show_exit_warning', False)
        loaded = access.read_test_settings(self.host)
        self.assertEqual(loaded['mini_player_style'], 'hourglass')
        self.assertEqual(loaded['mini_player_opacity'], 0.6)
        self.assertIs(loaded['show_exit_warning'], False)
        self.assertEqual(self.host.mini_player_opacity, 0.6)
        self.assertIs(self.host.show_exit_warning, False)

    def test_invalid_json_blocks_write_without_overwriting_it(self):
        self.path.write_text('{invalid}', encoding='utf-8')
        before=self.path.read_bytes()
        with self.assertRaises(access.SettingsAccessError):
            access.save_test_setting(self.host, 'volume_level', 55)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(hasattr(self.host,'volume_level'))

    def test_wrong_keys_and_values_blocked(self):
        for k,v in [('cloud_type_idx',1), ('auto_backup',True),
                    ('volume_level',True), ('volume_level',101),
                    ('mini_player_style','Free'),
                    ('mini_player_opacity_percent',0),
                    ('show_exit_warning',1)]:
            with self.subTest(k=k,v=v),self.assertRaises((ValueError,access.SettingsAccessError)):
                access.save_test_setting(self.host,k,v)
        self.assertFalse(self.path.exists())

    def test_missing_settings_json_creates_only_test_json(self):
        self.assertEqual(access.read_test_settings(self.host)['volume_level'],100)
        access.save_test_setting(self.host, 'volume_level', 85)
        self.assertEqual(json.loads(self.path.read_text('utf-8')),{'volume_level':85})

    def test_profile_guard_rejects_non_dev_install_and_wrong_mode(self):
        self.guard.stop()
        try:
            # Evaluate the real path/mode guard, not the temporary mock.
            with self.assertRaises(access.SettingsAccessError):
                access.check_test_settings_access(SimpleNamespace(is_test_mode=False))
        finally:
            self.guard.start()

    def test_save_error_does_not_update_host(self):
        with patch.object(access.os, 'replace', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                access.save_test_setting(self.host, 'show_exit_warning', False)
        self.assertFalse(self.path.exists())
        self.assertFalse(hasattr(self.host,'show_exit_warning'))
        self.assertFalse(list(self.path.parent.glob('.tt4-settings-*.tmp')))

    def test_source_scope_contains_no_database_or_cloud_mutations(self):
        source = Path(access.__file__).read_text('utf-8')
        for forbidden in ('DatabaseManager(', 'TaskRepository(', 'cloud_manager.',
                          'apply_pending_cloud_download(', 'save_settings('):
            self.assertNotIn(forbidden,source)

if __name__=='__main__':unittest.main()
