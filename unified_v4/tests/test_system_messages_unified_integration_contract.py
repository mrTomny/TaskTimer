"""Offline contract tests for the approved system message integration.

GUI interaction itself must still be checked on Windows/PyQt6.
"""
from __future__ import annotations

import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / 'unified_v4/system_messages_integration.py'
LIVE = ROOT / 'visual_prototype_v4/live_integration.py'
PREVIEW = ROOT / 'visual_system_messages_v4/window.py'


class SystemMessagesIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = ADAPTER.read_text(encoding='utf-8')
        cls.live = LIVE.read_text(encoding='utf-8')
        cls.adapter_tree = ast.parse(cls.adapter)
        cls.live_tree = ast.parse(cls.live)

    def test_two_real_call_sites_are_preserved(self):
        self.assertIn("'Файл недоступен', 'Исходный файл скриншота не найден.'", self.live)
        self.assertIn("'Хрона', f'Не удалось открыть встроенную Хрону: {exc}'", self.live)

    def test_real_call_sites_use_approved_message_adapter(self):
        self.assertIn('show_v4_information(self,', self.live)
        self.assertIn('show_v4_warning(self,', self.live)
        self.assertNotIn('QMessageBox.', self.live)

    def test_missing_file_check_still_returns_without_opening(self):
        fn = next(node for node in ast.walk(self.live_tree)
                  if isinstance(node, ast.FunctionDef) and node.name == '_open_file')
        guard = next(node for node in fn.body if isinstance(node, ast.If))
        self.assertTrue(any(isinstance(n, ast.Return) for n in ast.walk(guard)))
        self.assertTrue(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                            and n.func.attr == 'openUrl' for n in ast.walk(fn)))

    def test_athena_error_stays_in_exception_handler(self):
        fn = next(node for node in ast.walk(self.live_tree)
                  if isinstance(node, ast.FunctionDef) and node.name == '_ask_athena')
        self.assertTrue(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                            and n.func.id == 'show_v4_warning'
                            for h in (n for n in fn.body if isinstance(n, ast.Try))
                            for e in h.handlers for n in ast.walk(e)))

    def test_approved_preview_is_reused_not_repainted(self):
        self.assertIn('class V4LiveSystemMessage(SystemMessagesVisualPreview):', self.adapter)
        self.assertIn('super().__init__(kind)', self.adapter)
        self.assertTrue(PREVIEW.is_file())

    def test_no_demo_badge_on_live_messages(self):
        self.assertIn("setText(ui_text('TEST MODE'))", self.adapter)
        self.assertIn('tab.hide()', self.adapter)

    def test_live_messages_are_modal(self):
        self.assertIn('dialog.exec()', self.adapter)
        self.assertIn('Qt.WindowType.FramelessWindowHint', self.adapter)

    def test_error_details_are_read_only(self):
        self.assertIn('self.details.setPlainText(self.demo.details)', self.adapter)
        self.assertIn('self.copy_button.setVisible(bool(self.demo.details))', self.adapter)
        self.assertIn('self.details.hide()', self.adapter)

    def test_clipboard_only_on_explicit_click(self):
        self.assertIn('def copy_synthetic_error(self)', self.adapter)
        self.assertIn('QApplication.clipboard().setText(copyable_text(self.demo))', self.adapter)
        # Preview wires a button click to this overridden method.
        self.assertIn('self.copy_button.clicked.connect(self.copy_synthetic_error)', PREVIEW.read_text(encoding='utf-8'))

    def test_no_controller_or_filesystem_side_effects(self):
        for forbidden in ('TaskRepository', 'action_update_', 'requests.',
                          'QFileDialog', 'QTimer(', 'open(', 'unlink(', 'write_text('):
            self.assertNotIn(forbidden, self.adapter)


if __name__ == '__main__':
    unittest.main()
