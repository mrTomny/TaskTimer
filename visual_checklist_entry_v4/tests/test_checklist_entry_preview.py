"""Headless contract tests for the standalone V4 checklist entry visual demo."""
from __future__ import annotations
import ast
from pathlib import Path
import unittest

from visual_checklist_entry_v4.demo_model import (
    SAMPLE_TASK, SAMPLE_ITEM, LONG_ITEM, make_state,
    clean_entry, can_add, status_after_add,
)

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
WINDOW = (ROOT / 'window.py').read_text(encoding='utf-8')
LAUNCHER = (ROOT / 'launcher.py').read_text(encoding='utf-8')
THEME = (ROOT / 'theme.py').read_text(encoding='utf-8')


class ChecklistEntryModelTests(unittest.TestCase):
    def test_default_contains_demo_task(self):
        self.assertEqual(make_state().task, SAMPLE_TASK)

    def test_default_prepopulated(self):
        self.assertEqual(make_state().text, SAMPLE_ITEM)

    def test_empty_state(self):
        self.assertEqual(make_state('empty').text, '')

    def test_long_state(self):
        self.assertGreater(len(make_state('long').text), 100)
        self.assertEqual(make_state('long').text, LONG_ITEM)

    def test_invalid_state(self):
        with self.assertRaises(ValueError): make_state('unknown')

    def test_spaces_trimmed(self):
        self.assertEqual(clean_entry('  Проверить обмен  '), 'Проверить обмен')

    def test_no_unnecessary_case_change(self):
        self.assertEqual(clean_entry('Проверить БИК'), 'Проверить БИК')

    def test_empty_disabled(self):
        self.assertFalse(can_add(''))

    def test_whitespace_disabled(self):
        self.assertFalse(can_add('\t  '))

    def test_text_allowed(self):
        self.assertTrue(can_add('Проверить обмен'))

    def test_long_text_allowed(self):
        self.assertTrue(can_add(LONG_ITEM))

    def test_feedback_for_empty(self):
        self.assertIn('Введите', status_after_add(' '))

    def test_feedback_for_nonempty(self):
        self.assertIn('не сохранены', status_after_add(SAMPLE_ITEM))


class ChecklistEntryStaticContracts(unittest.TestCase):
    def test_all_modules_have_valid_python_syntax(self):
        for name in ('demo_model.py', 'theme.py', 'window.py', 'launcher.py'):
            ast.parse((ROOT / name).read_text(encoding='utf-8'), filename=name)

    def test_uses_shared_approved_close_button(self):
        self.assertIn('V4ChromeCloseButton', WINDOW)
        self.assertNotIn("QPushButton('×')", WINDOW)

    def test_uses_approved_mark_from_project(self):
        self.assertIn('approved_mark.png', WINDOW)
        self.assertNotIn('QPainterPath.addText', WINDOW)

    def test_is_standalone_and_not_integrated(self):
        for filename in ('window.py', 'launcher.py', 'demo_model.py'):
            source = (ROOT / filename).read_text(encoding='utf-8')
            tree = ast.parse(source)
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imported.append(node.module or '')
            for module in imported:
                self.assertFalse(module.startswith(('tabs', 'TaskTimer', 'unified_v4',
                                                    'sqlite3', 'requests', 'openai')),
                                 f'Forbidden import: {module}')
            for banned in ('action_update_subtasks.emit(', 'sqlite3.connect(',
                           'QSettings(', 'requests.post('):
                self.assertNotIn(banned, source)

    def test_has_no_write_to_project_storage(self):
        self.assertNotIn('write_text(', WINDOW)
        self.assertNotIn('write_bytes(', WINDOW)
        self.assertNotIn('QFileDialog', WINDOW)
        self.assertNotIn('QClipboard', WINDOW)

    def test_visual_controls_present(self):
        self.assertIn('QLineEdit', WINDOW)
        self.assertIn("QPushButton('Добавить')", WINDOW)
        self.assertIn("QPushButton('Отмена')", WINDOW)
        self.assertIn("setFixedSize(444, 258)", WINDOW)

    def test_transparent_close_control(self):
        self.assertIn('host.reject', WINDOW)
        self.assertIn('Qt.Key.Key_Escape', WINDOW)

    def test_demo_add_does_not_close_or_update_tasks(self):
        part = WINDOW.split('def _preview_add(self)')[1].split('def _set_feedback(self,')[0]
        self.assertIn('last_preview_value', part)
        self.assertNotIn('self.accept()', part)
        self.assertNotIn('self.close()', part)

    def test_counter_updates_as_text_changes(self):
        self.assertIn('textChanged.connect(self._on_text_changed)', WINDOW)
        self.assertIn('self.counter.setText', WINDOW)
        self.assertIn('setToolTip(value)', WINDOW)

    def test_styles_scoped_to_checklist(self):
        for key in ('checklistShell', 'checklistEntry', 'checklistCancel', 'checklistAdd'):
            self.assertIn(key, THEME)
        self.assertNotIn('QWidget {', THEME)

    def test_unsupported_full_application_launch_absent(self):
        self.assertIn('visual_checklist_entry_v4', LAUNCHER)
        self.assertNotIn('TaskTimer.py', LAUNCHER)


if __name__ == '__main__':
    unittest.main()
