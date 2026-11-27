"""No PyQt6 dependency required; verifies model and UI source contracts."""
from __future__ import annotations

import ast
from pathlib import Path
import unittest

from visual_system_messages_v4.demo_model import KINDS, MESSAGES, copyable_text, make_message

ROOT = Path(__file__).resolve().parents[1]


class MessageModelTests(unittest.TestCase):
    def test_exact_three_modes(self):
        self.assertEqual(KINDS, ('info', 'warning', 'error'))

    def test_every_variant_has_content(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                item = make_message(kind)
                self.assertEqual(kind, item.kind)
                self.assertTrue(item.heading)
                self.assertTrue(item.title)
                self.assertTrue(item.text)
                self.assertTrue(item.accent.startswith('#'))

    def test_details_reserved_for_error(self):
        self.assertFalse(MESSAGES['info'].details)
        self.assertFalse(MESSAGES['warning'].details)
        self.assertTrue(MESSAGES['error'].details)

    def test_long_text_is_longer_without_mutating_template(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                old = make_message(kind)
                long = make_message(kind, long_text=True)
                self.assertGreater(len(long.text), len(old.text))
                self.assertEqual(old, MESSAGES[kind])
                self.assertEqual(old.details, long.details)

    def test_invalid_variant_is_rejected(self):
        with self.assertRaises(ValueError):
            make_message('unknown')

    def test_copyable_text_is_only_demo(self):
        content = copyable_text(make_message('error'))
        self.assertIn('DEMO_ERROR', content)
        self.assertNotIn('Traceback (most recent call last):', content)

    def test_copyable_text_has_no_fake_error_for_info(self):
        content = copyable_text(make_message('info'))
        self.assertNotIn('DEMO_ERROR', content)


class SourceContractTests(unittest.TestCase):
    def _read(self, name):
        return (ROOT / name).read_text(encoding='utf-8')

    def test_python_syntax(self):
        for name in ('demo_model.py', 'window.py', 'theme.py', 'launcher.py'):
            with self.subTest(name=name):
                ast.parse(self._read(name), filename=name)

    def test_new_preview_does_not_use_live_tasktimer(self):
        for name in ('window.py', 'launcher.py', 'demo_model.py'):
            with self.subTest(name=name):
                tree = ast.parse(self._read(name))
                imports = [node.module or '' for node in ast.walk(tree)
                           if isinstance(node, ast.ImportFrom)]
                imports += [alias.name for node in ast.walk(tree)
                            if isinstance(node, ast.Import) for alias in node.names]
                self.assertFalse(any(x.startswith(('TaskTimer', 'tabs.', 'unified_v4.', 'AI.'))
                                     for x in imports))

    def test_approved_v4_close_control_used(self):
        source = self._read('window.py')
        self.assertIn('V4ChromeCloseButton', source)
        self.assertNotIn("QPushButton('×')", source)
        self.assertIn('approved_mark.png', source)

    def test_all_states_in_selector(self):
        src = self._read('window.py')
        for name in ('Информация', 'Предупреждение', 'Ошибка'):
            self.assertIn(name, src)

    def test_no_global_stylesheet(self):
        src = self._read('window.py')
        self.assertNotIn('QApplication.setStyleSheet(', src)
        self.assertIn('self.setStyleSheet(STYLE)', src)

    def test_no_external_requests_or_real_persistence(self):
        src = ''.join(self._read(name) for name in ('window.py', 'launcher.py', 'demo_model.py'))
        for token in ('requests.', 'urllib.', 'httpx.', 'sqlite3.', 'controller.',
                      'action_update', 'get_notes(', 'subprocess.', 'os.system('):
            self.assertNotIn(token, src)

    def test_clipboard_is_only_user_action(self):
        src = self._read('window.py')
        self.assertIn('self.copy_button.clicked.connect(self.copy_synthetic_error)', src)
        self.assertIn('QApplication.clipboard().setText(copyable_text(self.demo))', src)

    def test_error_details_are_readonly(self):
        src = self._read('window.py')
        self.assertIn('self.details.setReadOnly(True)', src)
        self.assertIn('self.details.hide()', src)

    def test_long_text_has_scroll(self):
        src = self._read('window.py')
        self.assertIn('QScrollArea', src)
        self.assertIn('ScrollBarAsNeeded', src)
        self.assertIn('WidgetWidth', src)

    def test_styles_match_approved_palette(self):
        style = self._read('theme.py')
        self.assertIn('#10131B', style)
        self.assertIn('#92583A', style)
        self.assertNotIn('QPushButton#v4ChromeClose', style)

    def test_supports_esc_close(self):
        self.assertIn('Qt.Key.Key_Escape', self._read('window.py'))

    def test_window_stays_compact(self):
        source = self._read('window.py')
        self.assertIn('DEFAULT_WIDTH = 448', source)
        self.assertIn('DEFAULT_HEIGHT = 326', source)
        self.assertIn('self.setFixedSize', source)


if __name__ == '__main__':
    unittest.main()
