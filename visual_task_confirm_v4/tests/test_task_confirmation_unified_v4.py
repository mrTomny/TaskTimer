"""Source/decision-contract tests; real Qt rendering requires Windows."""
from __future__ import annotations
import ast
from pathlib import Path
import unittest
from visual_task_confirm_v4.demo_model import MODE_SUCCESS, MODE_COMPLETE, make_state

ROOT = Path(__file__).resolve().parents[2]
LIVE = (ROOT / 'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')
BRIDGE = (ROOT / 'visual_task_confirm_v4/live_integration.py').read_text(encoding='utf-8')
PREVIEW = (ROOT / 'visual_task_confirm_v4/window.py').read_text(encoding='utf-8')

class TaskConfirmationUnifiedContract(unittest.TestCase):
    def test_python_syntax(self):
        for code in (LIVE, BRIDGE): ast.parse(code)
    def test_previous_preview_is_preserved(self):
        self.assertIn('class TaskConfirmationPreview(QDialog):', PREVIEW)
        self.assertIn("self.status.setText(demo_feedback(choice))", PREVIEW)
    def test_approved_modal_reused(self):
        self.assertIn('class LiveTaskConfirmationV4(TaskConfirmationPreview):', BRIDGE)
    def test_real_task_metadata(self):
        self.assertIn("getattr(task, 'task', '')", BRIDGE)
        self.assertIn("getattr(task, 'client', '')", BRIDGE)
    def test_two_modes(self):
        self.assertIn('MODE_SUCCESS', BRIDGE)
        self.assertIn('MODE_COMPLETE', BRIDGE)
        self.assertEqual(make_state(MODE_SUCCESS).primary_label, 'Отметить этап')
        self.assertEqual(make_state(MODE_COMPLETE).primary_label, 'Завершить задачу')
    def test_confirmation_result_from_exec(self):
        self.assertIn('return dialog.exec() == QDialog.DialogCode.Accepted', BRIDGE)
    def test_accept_and_reject_explicit(self):
        self.assertIn("if choice == 'confirm':", BRIDGE)
        self.assertIn('self.accept()', BRIDGE)
        self.assertIn("elif choice == 'cancel':", BRIDGE)
        self.assertIn('self.reject()', BRIDGE)
    def test_close_button_is_existing_preview(self):
        self.assertIn('V4ChromeCloseButton(', PREVIEW)
        self.assertIn('host.reject', PREVIEW)
        self.assertIn('self.reject()', PREVIEW)
    def test_no_new_data_writes_in_bridge(self):
        for name in ('save(', 'commit(', 'delete(', 'action_mark_success.emit(', 'action_complete_task.emit('):
            self.assertNotIn(name, BRIDGE)
    def test_event_calls_after_confirmation_only(self):
        parsed=ast.parse(LIVE)
        cls=next(c for c in parsed.body if isinstance(c, ast.ClassDef) and c.name=='LiveWorkspaceV4')
        for meth,event,mode in (('_confirm_success','action_mark_success','MODE_SUCCESS'),('_confirm_complete','action_complete_task','MODE_COMPLETE')):
            fun=next(c for c in cls.body if isinstance(c, ast.FunctionDef) and c.name==meth)
            condition=next(n for n in fun.body if isinstance(n, ast.If))
            self.assertIn('confirm_live_task',ast.unparse(condition.test))
            self.assertIn(mode,ast.unparse(condition.test))
            self.assertIn(event,ast.unparse(condition.body))
            self.assertEqual(len(condition.orelse),0)
    def test_original_handlers_not_replaced(self):
        self.assertIn('events.action_mark_success.emit(task)',LIVE)
        self.assertIn('events.action_complete_task.emit(task)',LIVE)
    def test_no_new_scheduler(self):
        self.assertNotIn('QTimer',BRIDGE)
        self.assertNotIn('TaskRepository',BRIDGE)
        self.assertNotIn('DatabaseManager',BRIDGE)

if __name__ == '__main__':unittest.main()
