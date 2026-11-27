"""Regression gates for the removal of the old UI and bootstrap."""
import ast
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
class StandaloneV4(unittest.TestCase):
    def test_old_files_absent(self):
        for rel in ('TaskTimer.py','tabs/interface_ui.py','tabs/modern_ui.py','tabs/dashboard_ui.py','tasktimer_v4/workspace.py','visual_prototype_v4/live_launcher.py','tests/TaskTimer.py'):
            self.assertFalse((ROOT/rel).exists(),rel)
        self.assertFalse(list((ROOT/'tabs').glob('classic4_*.py')))
    def test_host_does_not_import_old_ui(self):
        tree=ast.parse((ROOT/'unified_v4/host.py').read_text('utf-8'))
        for node in ast.walk(tree):
            if isinstance(node,(ast.Import,ast.ImportFrom)):
                source=ast.unparse(node)
                for old in ('tabs.interface_ui','tabs.modern_ui','tabs.dashboard_ui','tabs.classic4','tasktimer_v4.workspace','from TaskTimer'):
                    self.assertNotIn(old,source)
    def test_only_v4_registered(self):
        launcher=(ROOT/'unified_v4/launcher.py').read_text('utf-8')
        self.assertEqual(launcher.count('register_workspace('),1)
        self.assertIn('REGISTERED_WORKSPACES.clear()',launcher)
        self.assertIn('UnifiedWorkspaceV4)',launcher)
    def test_resource_helper_is_independent(self):
        from unified_v4.resources import get_resource_path
        self.assertEqual(Path(get_resource_path('TaskTimer.ico')),ROOT/'TaskTimer.ico')
    def test_spec_has_no_old_preview_package(self):
        spec=(ROOT/'TaskTimer.spec').read_text('utf-8')
        self.assertNotIn('tasktimer_v4/mark.png',spec)
        self.assertNotIn("'tasktimer_v4'",spec)
