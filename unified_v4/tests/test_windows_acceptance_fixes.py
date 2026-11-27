"""Windows Acceptance Fixes 01: pure contracts and source-level UI safeguards."""
import ast
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]


class WindowsAcceptanceFixes(unittest.TestCase):
    def test_priority_then_nearest_deadline(self):
        text = (ROOT/'visual_prototype_v4/live_adapter.py').read_text('utf-8')
        fn = next(node for node in ast.parse(text).body
                  if isinstance(node, ast.FunctionDef) and node.name == 'order_live_task_views')
        namespace = {'datetime': datetime}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), 'sorting', 'exec'), namespace)
        order = namespace['order_live_task_views']
        views = [SimpleNamespace(id=i, state=s, deadline=d) for i,s,d in [
            (1,'Ожидает','15.11.2026 14:00'), (2,'В работе','17.11.2026 10:00'),
            (3,'Просрочено','13.11.2026 08:00'), (4,'В работе','14.11.2026 12:00'),
            (5,'Ожидает','14.11.2026 09:00'), (6,'Просрочено','12.11.2026 08:00'),
            (7,'Ожидает','—'), (8,'Ожидает','14.11.2026 09:00')]]
        original = list(views)
        self.assertEqual([v.id for v in order(views)], [6,3,4,2,5,8,1,7])
        self.assertEqual(views, original)

    def test_athena_enter_is_consumed_and_shift_enter_available(self):
        src = (ROOT/'visual_athena_v4/window.py').read_text('utf-8')
        self.assertIn('class AthenaPromptEdit(QTextEdit)', src)
        self.assertIn('self.input=AthenaPromptEdit()', src)
        self.assertIn('self.input.send_requested.connect(self._send)', src)
        self.assertIn('Qt.KeyboardModifier.ShiftModifier', src)
        self.assertIn('event.accept()', src)

    def test_undo_redo_available_in_task_context(self):
        src = (ROOT/'unified_v4/workspace.py').read_text('utf-8')
        self.assertIn("add('Отменить изменение  ·  Ctrl+Alt+Z', 'undo')", src)
        self.assertIn("add('Повторить изменение  ·  Ctrl+Alt+Y', 'redo')", src)
        self.assertIn("if command == 'undo':", src)
        self.assertIn("elif command == 'redo':", src)

    def test_app_timezone_used_for_deadline_comparison(self):
        src = (ROOT/'visual_prototype_v4/live_adapter.py').read_text('utf-8')
        self.assertIn('time_service.now(tz_offset)', src)
        self.assertIn('normalize_datetime(due, tz_offset)', src)
        self.assertIn('due_in_app_tz <= now', src)

if __name__ == '__main__':
    unittest.main()
