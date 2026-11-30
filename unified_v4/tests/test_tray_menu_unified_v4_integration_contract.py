"""Offline contract and behavioral tests for live TEST-only tray styling.

The real Windows native tray appearance and restore/quit are tested on Windows.
"""
from __future__ import annotations
import ast
import hashlib
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / 'unified_v4/launcher.py'
ADAPTER = ROOT / 'unified_v4/tray_menu_integration.py'
PREVIEW = ROOT / 'visual_tray_v4/theme.py'
BASE = ROOT / 'unified_v4/host.py'

class FakeMenu:
    def __init__(self):
        self.name = None
        self.style = None
        self.actions = ['Развернуть окно', 'Выход (Ctrl+Q)']
    def setObjectName(self, value): self.name = value
    def setStyleSheet(self, value): self.style = value

class FakeHost:
    def __init__(self, available=True):
        self.tray_menu = FakeMenu() if available else None
        self.tray_icon = object() if available else None

class TrayV4IntegrationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launcher = HOST.read_text('utf-8')
        cls.adapter = ADAPTER.read_text('utf-8')
        cls.theme = PREVIEW.read_text('utf-8')
        cls.base = BASE.read_text('utf-8')
        ns = {'__name__': 'standalone_adapter_test'}
        # Import of approved stylesheet is pure and has no Qt dependencies.
        from visual_tray_v4.theme import TRAY_MENU_STYLE
        ns['TRAY_MENU_STYLE'] = TRAY_MENU_STYLE
        tree = ast.parse(cls.adapter)
        funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
        exec(compile(ast.Module(body=funcs, type_ignores=[]), str(ADAPTER), 'exec'), ns)
        cls.apply = staticmethod(ns['apply_approved_tray_menu_style'])
        cls.approved_style = TRAY_MENU_STYLE

    def test_all_source_parses(self):
        for value in (self.launcher,self.adapter,self.theme):
            ast.parse(value)
    def test_reuses_preview_style(self):
        self.assertIn('from visual_tray_v4.theme import TRAY_MENU_STYLE',self.adapter)
        self.assertIn('QMenu#trayV4Menu',self.approved_style)
        self.assertIn('QMenu#trayV4Menu::item:selected',self.approved_style)
    def test_restores_original_tray_lifecycle(self):
        self.assertIn('result = super().setup_tray_icon()',self.launcher)
        self.assertIn('result = super().apply_theme()',self.launcher)
        self.assertEqual(self.launcher.count('apply_approved_tray_menu_style(self)'),2)
    def test_original_actions_are_preserved(self):
        for code in ('self.tray_menu.addAction("Развернуть окно").triggered.connect(self.restore_window)',
                     'self.tray_menu.addAction("Выход (Ctrl+Q)").triggered.connect(self.quit_app)',
                     'self.tray_icon.activated.connect(self.tray_icon_activated)'):
            self.assertIn(code,self.base)
        self.assertNotIn('addAction(',self.adapter)
        self.assertNotIn('triggered.connect(',self.adapter)
    def test_existing_menu_only(self):
        self.assertNotIn('QMenu(',self.adapter)
        self.assertNotIn('QSystemTrayIcon(',self.adapter)
        self.assertNotIn('setContextMenu(',self.adapter)
    def test_styling_fake_menu(self):
        host=FakeHost()
        self.assertTrue(self.apply(host))
        self.assertEqual(host.tray_menu.name,'trayV4Menu')
        self.assertEqual(host.tray_menu.style,self.approved_style)
        self.assertEqual(host.tray_menu.actions,['Развернуть окно','Выход (Ctrl+Q)'])
    def test_style_idempotent(self):
        host=FakeHost()
        self.assertTrue(self.apply(host))
        self.assertTrue(self.apply(host))
        self.assertEqual(len(host.tray_menu.actions),2)
    def test_missing_tray_is_safe(self):
        host=FakeHost(available=False)
        self.assertFalse(self.apply(host))
    def test_no_new_persistence_or_application_services(self):
        for forbidden in ('sqlite3','save_settings(', 'quit_app(', 'restore_window(',
                          'QApplication.quit(', 'setWindowFlags(', 'setQuitOnLastWindowClosed('):
            self.assertNotIn(forbidden,self.adapter)
    def test_launcher_still_requires_dev(self):
        self.assertIn("not dev_root_allowed(root)",self.launcher)
        self.assertIn("with launch_session():",self.launcher)
        self.assertIn("profile != spec.directory.resolve()",self.launcher)
    def test_production_icons_untouched(self):
        self.assertIn('tray_icon.setIcon(approved_icon)',self.launcher)
        self.assertNotIn('TaskTimer.ico',self.adapter)
    def test_theme_mutation_is_scoped(self):
        self.assertIn("menu.setObjectName('trayV4Menu')",self.adapter)
        self.assertIn('menu.setStyleSheet(TRAY_MENU_STYLE)',self.adapter)
        self.assertNotIn('app.setStyleSheet',self.adapter)

if __name__=='__main__': unittest.main()
