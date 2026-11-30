"""Static safety checks for the TaskTimer --test profile (no PyQt or user files)."""
import ast
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def function_node(file_name, func_name):
    tree = ast.parse((ROOT / file_name).read_text(encoding='utf-8-sig'))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            return node
    raise AssertionError(f"Missing function: {file_name}:{func_name}")


class TestSandboxIsolation(unittest.TestCase):
    def test_data_root_is_separate(self):
        node = function_node('tabs/utils.py', 'get_app_dir')
        module = ast.Module(body=[node], type_ignores=[])
        ns = {'os': os}
        exec(compile(ast.fix_missing_locations(module), 'tabs/utils.py', 'exec'), ns)
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {'APPDATA': temp}):
                with patch.object(sys, 'argv', ['TaskTimer.py']):
                    live = Path(ns['get_app_dir']())
                with patch.object(sys, 'argv', ['TaskTimer.py', '--test']):
                    test = Path(ns['get_app_dir']())
                self.assertEqual(live.name, 'TaskTimer')
                self.assertEqual(test.name, 'TaskTimer_TestSandbox')
                self.assertNotEqual(live, test)
                self.assertTrue(test.is_dir())

    def test_cloud_entry_points_have_test_guard(self):
        for method in ('upload_to_cloud','download_from_cloud', '_start_tasktimer_cloud_exit_backup'):
            node = function_node('unified_v4/host.py', method)
            body = ast.unparse(node.body[0])
            self.assertIn('self.is_test_mode', body, method)
        for method in ('on_tasktimer_cloud_create', 'on_tasktimer_cloud_join',
                       'on_tasktimer_cloud_create_recovery', 'on_tasktimer_cloud_restore',
                       'on_tasktimer_cloud_upload', 'on_tasktimer_cloud_download'):
            node = function_node('tabs/settings.py', method)
            self.assertIn('is_test_mode', ast.unparse(node.body[0]), method)

    def test_updates_disabled_in_test(self):
        for method in ('manual_check_for_updates', 'background_check_for_updates', 'perform_update'):
            node = function_node('unified_v4/host.py', method)
            self.assertIn('self.is_test_mode', ast.unparse(node.body[0]), method)

    def test_no_production_assets_migrated(self):
        text = (ROOT/'unified_v4/host.py').read_text(encoding='utf-8')
        self.assertIn('if not self.is_test_mode and not self._v4_profile_session:\n            apply_pending_cloud_download', text)
        load = ast.unparse(function_node('unified_v4/host.py', 'load_settings'))
        self.assertIn('verified_test_screenshot_folder(self.test_screenshots_dir,', load)
        self.assertIn('if self.is_test_mode else', load)

    def test_source_python_syntax(self):
        for relative in ('unified_v4/host.py', 'tabs/utils.py','tabs/settings.py'):
            ast.parse((ROOT/relative).read_text(encoding='utf-8-sig'))

if __name__ == '__main__':
    unittest.main()
