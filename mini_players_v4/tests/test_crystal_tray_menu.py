"""Regression for Qt6 tray insertAction signature and existing tray actions."""
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'unified_v4' / 'crystal_tray_integration.py'


class FakeAction:
    def __init__(self, text, parent):
        self._text = text
        self._parent = parent
        self._enabled = True
        self.triggered = types.SimpleNamespace(connect=self._connect)
        self.callback = None

    def _connect(self, callback):
        self.callback = callback

    def text(self):
        return self._text

    def setEnabled(self, value):
        self._enabled = value

    def trigger(self):
        if self._enabled and self.callback:
            self.callback(False)


class FakeMenu:
    def __init__(self):
        self._actions = []

    def actions(self):
        return list(self._actions)

    def addAction(self, action):
        if not isinstance(action, FakeAction):
            raise TypeError('QMenu.addAction expects QAction in this test')
        self._actions.append(action)
        return action

    def insertAction(self, before, action):
        # This reproduces the exact PyQt6 contract that failed in production.
        if not isinstance(action, FakeAction):
            raise TypeError('insertAction(before, action) requires QAction')
        self._actions.insert(self._actions.index(before), action)
        return action

    def insertSeparator(self, before):
        self._actions.insert(self._actions.index(before), FakeAction('---', self))

    def addSeparator(self):
        self._actions.append(FakeAction('---', self))


class CrystalTrayQActionContract(unittest.TestCase):
    def test_insert_into_existing_tray_and_idempotence(self):
        qt = types.ModuleType('PyQt6')
        qt.__path__ = []
        gui = types.ModuleType('PyQt6.QtGui')
        gui.QAction = FakeAction
        widgets = types.ModuleType('PyQt6.QtWidgets')
        widgets.QSystemTrayIcon = type('FakeTray', (), {'isSystemTrayAvailable': staticmethod(lambda: True)})
        spec = importlib.util.spec_from_file_location('_isolated_crystal_tray_menu_test', FILE)
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'PyQt6': qt, 'PyQt6.QtGui': gui, 'PyQt6.QtWidgets': widgets}):
            spec.loader.exec_module(mod)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'TaskTimer_TestSandbox'
                root.mkdir()
                menu = FakeMenu()
                original = FakeAction('Existing: Open TaskTimer', menu)
                menu.addAction(original)
                calls = []
                ws = types.SimpleNamespace(launch_mini_player=lambda: calls.append('launch'))
                host = types.SimpleNamespace(is_test_mode=True, app_dir=str(root),
                                             tray_icon=object(), tray_menu=menu,
                                             _v4_crystal_workspace=ws)
                mod.install_crystal_tray(host)
                labels = [item.text() for item in menu.actions()]
                self.assertEqual(labels, [
                    'Мини-плеер V4 — открыть',
                    '---',
                    'Existing: Open TaskTimer',
                ])
                host._crystal_tray_actions[0].trigger()
                self.assertEqual(calls, ['launch'])
                mod.install_crystal_tray(host)
                self.assertEqual(len(menu.actions()), 3, 'No duplicate tray actions')

    def test_empty_menu_and_profile_guard(self):
        qt = types.ModuleType('PyQt6')
        qt.__path__ = []
        gui = types.ModuleType('PyQt6.QtGui')
        gui.QAction = FakeAction
        widgets = types.ModuleType('PyQt6.QtWidgets')
        widgets.QSystemTrayIcon = type('FakeTray', (), {'isSystemTrayAvailable': staticmethod(lambda: False)})
        spec = importlib.util.spec_from_file_location('_isolated_crystal_empty_tray_test', FILE)
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'PyQt6': qt, 'PyQt6.QtGui': gui, 'PyQt6.QtWidgets': widgets}):
            spec.loader.exec_module(mod)
            with tempfile.TemporaryDirectory() as tmp:
                profile = Path(tmp) / 'TaskTimer_TestSandbox'
                profile.mkdir()
                host = types.SimpleNamespace(is_test_mode=True, app_dir=str(profile),
                                             tray_icon=object(), tray_menu=FakeMenu())
                mod.install_crystal_tray(host)
                self.assertEqual(len(host.tray_menu.actions()), 2)
                self.assertFalse(host._crystal_tray_actions[0]._enabled)
                wrong = types.SimpleNamespace(is_test_mode=False, app_dir=str(profile),
                                              tray_icon=object(), tray_menu=FakeMenu())
                with self.assertRaisesRegex(RuntimeError, 'outside DEV TEST'):
                    mod.install_crystal_tray(wrong)


if __name__ == '__main__':
    unittest.main()
