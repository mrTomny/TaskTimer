"""Static and pure-model regression checks for checklist V4 TEST integration.

Headless tests run without PyQt6. Windows GUI acceptance is performed separately.
"""
from __future__ import annotations
import ast
from pathlib import Path
import unittest
from visual_checklist_entry_v4.demo_model import can_add, clean_entry

PROJECT = Path(__file__).resolve().parents[2]
PREVIEW = (PROJECT / 'visual_checklist_entry_v4/window.py').read_text(encoding='utf-8')
BRIDGE = (PROJECT / 'visual_checklist_entry_v4/live_integration.py').read_text(encoding='utf-8')
LIVE = (PROJECT / 'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')


def method_ast(source, class_name, method_name):
    tree = ast.parse(source)
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    return next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == method_name)


class ChecklistEntryIntegrationContract(unittest.TestCase):
    def test_syntax(self):
        for code in (BRIDGE, LIVE, PREVIEW):
            ast.parse(code)

    def test_approved_preview_is_reused_not_repainted(self):
        self.assertIn('class LiveChecklistEntryV4(ChecklistEntryPreview):', BRIDGE)
        self.assertIn('setFixedSize(444, 258)', PREVIEW)
        self.assertIn('V4ChromeCloseButton', PREVIEW)
        self.assertNotIn('class ChecklistEntryPreview', BRIDGE)

    def test_real_task_title_and_test_badge(self):
        self.assertIn("getattr(task, 'task', '')", BRIDGE)
        self.assertIn("badge.setText('TEST MODE')", BRIDGE)
        self.assertIn("text='', kind='empty'", BRIDGE)

    def test_modal_cancel_enter_close_semantics(self):
        self.assertIn('self.accept()', BRIDGE)
        self.assertIn('self.reject()', PREVIEW)
        self.assertIn('dialog.exec() == QDialog.DialogCode.Accepted', BRIDGE)
        self.assertIn('return None', BRIDGE)
        self.assertIn('self.entry.returnPressed.connect(self._preview_add)', PREVIEW)
        self.assertIn('host.reject', PREVIEW)

    def test_valid_and_blank(self):
        self.assertFalse(can_add('   '))
        self.assertTrue(can_add(' Проверить обмен '))
        self.assertEqual(clean_entry(' Проверить обмен '), 'Проверить обмен')

    def test_bridge_does_not_write_or_use_new_db(self):
        for text in ('action_update_subtasks.emit(', 'DatabaseManager(',
                     'TaskRepository(', 'sqlite3.', 'save(', 'QTimer('):
            self.assertNotIn(text, BRIDGE)

    def test_single_entry_point_both_inspector_and_menu(self):
        src = (PROJECT / 'unified_v4/workspace.py').read_text(encoding='utf-8')
        self.assertIn('home._add_check()', src)
        init = method_ast(LIVE, 'LiveWorkspaceV4', '__init__')
        self.assertIn('self.inspector.on_add_check = self._add_check', ast.unparse(init))

    def test_old_qinputdialog_removed(self):
        self.assertNotIn('QInputDialog.getText', LIVE)
        self.assertNotIn('QInputDialog', LIVE)
        fun = method_ast(LIVE, 'LiveWorkspaceV4', '_add_check')
        self.assertIn('prompt_live_checklist_entry(self, task)', ast.unparse(fun))

    def test_only_existing_event_emits(self):
        fun = method_ast(LIVE, 'LiveWorkspaceV4', '_add_check')
        code = ast.unparse(fun)
        self.assertEqual(code.count('events.action_update_subtasks.emit('), 1)
        self.assertIn("'completed': False", code)
        self.assertIn("'text': text.strip()", code)
        self.assertIn('self.task_repo.get_by_id(task.id)', code)

    def test_other_task_operations_untouched(self):
        self.assertIn('events.action_start_work.emit(task)', LIVE)
        self.assertIn('events.action_mark_success.emit(task)', LIVE)
        self.assertIn('events.action_complete_task.emit(task)', LIVE)
        self.assertIn('events.action_update_task_notes.emit(', LIVE)


if __name__ == '__main__':
    unittest.main()
