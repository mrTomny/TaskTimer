"""Static and pure-Python regression checks for V4 Calculator integration."""
import ast
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch
import types
import sys

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / 'unified_v4/launcher.py'
MIXIN = ROOT / 'unified_v4/calculator_integration.py'
PREVIEW = ROOT / 'visual_calculator_v4/window.py'
THEME = ROOT / 'visual_calculator_v4/theme.py'
HOST = ROOT / 'unified_v4/host.py'

class CalculatorUnifiedV4IntegrationContract(unittest.TestCase):
    def test_sources_parse(self):
        for p in (LAUNCHER, MIXIN, PREVIEW, THEME):
            ast.parse(p.read_text('utf-8'))
    def test_unified_only_host_override(self):
        text = LAUNCHER.read_text('utf-8')
        self.assertIn('class V4DialogHost(UnifiedModalHostMixin, V4Host):', text)
        self.assertIn('return open_visual_calculator(self)', text)
        self.assertIn('TaskTimer-4-DEV', text)
    def test_preexisting_shortcut_kept(self):
        text = HOST.read_text('utf-8')
        self.assertIn('QKeySequence("Ctrl+K")', text)
        self.assertIn('activated.connect(self.open_calculator)', text)
    def test_nonmodal_floating_window(self):
        text = MIXIN.read_text('utf-8')
        self.assertIn('dialog.show()', text)
        self.assertNotIn('dialog.exec()', text)
        self.assertIn('dialog.raise_()', text)
    def test_only_reuses_accepted_preview(self):
        text = MIXIN.read_text('utf-8')
        self.assertIn('from visual_calculator_v4.window import CalculatorVisualPreview', text)
        self.assertIn('isinstance(dialog, CalculatorVisualPreview)', text)
    def test_reused_window_does_not_duplicate(self):
        text = MIXIN.read_text('utf-8')
        self.assertIn('if dialog.isVisible():', text)
        self.assertIn('host.calc_window = dialog', text)
    def test_dev_root_guard(self):
        self.assertIn("not dev_root_allowed(root)", MIXIN.read_text('utf-8'))
    def test_test_mode_guard(self):
        self.assertIn("getattr(host, 'is_test_mode', False)", MIXIN.read_text('utf-8'))
    def test_profile_guard(self):
        self.assertIn("Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox'", MIXIN.read_text('utf-8'))
    def test_no_business_side_effects(self):
        text = MIXIN.read_text('utf-8')
        for token in ('sqlite3', 'open(', 'write_text', 'cloud', 'requests.',
                      'QSettings', 'from tabs.calculator import', 'DatabaseManager'):
            self.assertNotIn(token, text)
    def test_accepted_compact_dimensions_unchanged(self):
        self.assertIn('self.resize(356, 465)', PREVIEW.read_text('utf-8'))
        self.assertIn('self.setMinimumSize(344, 452)', PREVIEW.read_text('utf-8'))
    def test_accepted_preview_exact_hash(self):
        self.assertEqual(hashlib.sha256(PREVIEW.read_bytes()).hexdigest(),
                         '98f8ab97d715aefc617a6acc71386623445d5403412763c968d7ad3442450c46')
    def test_accepted_theme_exact_hash(self):
        self.assertEqual(hashlib.sha256(THEME.read_bytes()).hexdigest(),
                         'fe05e9c43f0aed17c6be85ad4c9edb796f9247c8df801bfb3a65b5d9be4df768')
    def test_calc_engine_not_overridden(self):
        text = MIXIN.read_text('utf-8')
        self.assertNotIn('def calculate(', text)
        self.assertNotIn('def evaluate(', text)
    def test_calculator_does_not_add_navigation_route(self):
        text = (ROOT / 'unified_v4/workspace.py').read_text('utf-8')
        self.assertIn("ROUTES = ('home', 'notes', 'calendar', 'analytics', 'archive', 'settings', 'athena')", text)
        self.assertNotIn("'calculator':", text)
    def test_app_icon_configuration_preserved(self):
        text = LAUNCHER.read_text('utf-8')
        self.assertIn('app.setWindowIcon(approved_icon)', text)
        self.assertIn('tray_icon.setIcon(approved_icon)', text)
    def test_legacy_calculator_kept(self):
        text = HOST.read_text('utf-8')
        self.assertIn('from tabs.calculator import CalculatorWindow', text)
        self.assertIn('self.calc_window = CalculatorWindow(', text)
    def test_duplicate_shortcut_keeps_one_window(self):
        from unified_v4 import calculator_integration as integration
        class DummyDialog:
            count = 0
            def __init__(self):
                type(self).count += 1
                self.visible = False
                self.show_count = 0
                self.raise_count = 0
            def isVisible(self): return self.visible
            def show(self):
                self.visible = True
                self.show_count += 1
            def raise_(self): self.raise_count += 1
            def activateWindow(self): pass
        host = types.SimpleNamespace(is_test_mode=True)
        module = types.ModuleType('visual_calculator_v4.window')
        module.CalculatorVisualPreview = DummyDialog
        with patch.object(integration, '_assert_visual_test_host') as guard, patch.object(integration, '_prepare_live_calculator') as prepare, patch.dict(sys.modules, {'visual_calculator_v4.window':module}):
            integration.open_visual_calculator(host)
            first = host.calc_window
            integration.open_visual_calculator(host)
            self.assertIs(first, host.calc_window)
            self.assertEqual(first.show_count, 1)
            self.assertEqual(first.raise_count, 2)
            self.assertEqual(DummyDialog.count, 1)
            self.assertEqual(guard.call_count, 2)
            prepare.assert_called_once_with(first)
    def test_closed_calculator_can_reopen(self):
        from unified_v4 import calculator_integration as integration
        class DummyDialog:
            count=0
            def __init__(self):
                self.visible=False
                type(self).count+=1
            def show(self): self.visible=True
            def isVisible(self): return self.visible
            def raise_(self): pass
            def activateWindow(self): pass
        host=types.SimpleNamespace(is_test_mode=True)
        module=types.ModuleType('visual_calculator_v4.window')
        module.CalculatorVisualPreview=DummyDialog
        with patch.object(integration, '_assert_visual_test_host'), patch.object(integration, '_prepare_live_calculator') as prepare, patch.dict(sys.modules, {'visual_calculator_v4.window':module}):
            integration.open_visual_calculator(host)
            host.calc_window.visible=False
            integration.open_visual_calculator(host)
            self.assertTrue(host.calc_window.visible)
            self.assertEqual(DummyDialog.count,1)
            prepare.assert_called_once_with(host.calc_window)
    def test_production_guard_prevents_any_import(self):
        from unified_v4 import calculator_integration as integration
        # A real DEV checkout passes the root guard; simulate a production
        # path explicitly so this safety test is deterministic everywhere.
        production_path = ROOT.parent / 'TaskTimer' / 'unified_v4' / 'calculator_integration.py'
        with patch.object(integration, '__file__', str(production_path)):
            with self.assertRaisesRegex(RuntimeError, 'TaskTimer-4-DEV'):
                integration.open_visual_calculator(types.SimpleNamespace(is_test_mode=True))

if __name__=='__main__': unittest.main()
