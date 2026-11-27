"""Pure contracts for the LIVE task priority and embedded calendar surface."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = (ROOT / 'visual_prototype_v4/live_adapter.py').read_text(encoding='utf-8')
LIVE = (ROOT / 'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')
WORKSPACE = (ROOT / 'unified_v4/workspace.py').read_text(encoding='utf-8')


def load_pure_order():
    """Execute only the sorting function, avoiding Qt/database initialization."""
    mod = ast.parse(ADAPTER)
    fn = next(n for n in mod.body if isinstance(n, ast.FunctionDef)
              and n.name == 'order_live_task_views')
    code = compile(ast.Module(body=[fn], type_ignores=[]), 'priority_test', 'exec')
    namespace = {}
    exec(code, namespace)
    return namespace['order_live_task_views']


class TaskPriorityCalendarContracts(unittest.TestCase):
    def test_desired_status_order(self):
        items = [SimpleNamespace(id=i, state=s) for i, s in enumerate((
            'Ожидает', 'В работе', 'Просрочено', 'План', 'Просрочено',
            'Готово', 'В работе', 'Ожидает'))]
        original = list(items)
        result = load_pure_order()(items)
        self.assertEqual([x.state for x in result], [
            'Просрочено', 'Просрочено', 'В работе', 'В работе',
            'Ожидает', 'Ожидает', 'План', 'Готово'])
        self.assertEqual([x.id for x in result], [2, 4, 1, 6, 0, 7, 3, 5])
        self.assertEqual(items, original)  # repository order is unchanged

    def test_unknown_status_last_and_empty(self):
        sort = load_pure_order()
        self.assertEqual(sort([]), [])
        values = [SimpleNamespace(state=s) for s in ('Неизвестно','Ожидает')]
        self.assertEqual([x.state for x in sort(values)], ['Ожидает','Неизвестно'])

    def test_refresh_and_tick_both_use_priority(self):
        self.assertEqual(LIVE.count('self.sidebar.tasks=order_live_task_views('), 2)
        self.assertIn('previous_order = [(view.id, view.state, view.is_today, view.deadline)', LIVE)
        self.assertIn('if current_order != previous_order or current_day != previous_day', LIVE)
        self.assertIn('self.sidebar.filter_items()', LIVE)
        self.assertIn('if v.id==existing_id', LIVE)
        self.assertNotIn('task_repo.update(', ADAPTER)

    def test_calendar_solid_continuous_surface(self):
        self.assertIn("QFrame#detail { background:#20222B", WORKSPACE)
        self.assertIn("self._align_scroll_surface(page.detail.scroll, '#20222B')", WORKSPACE)
        self.assertIn("self._align_scroll_surface(page.scroller, '#1B1D26')", WORKSPACE)
        self.assertIn('page.setStyleSheet(CALENDAR_STYLE)', WORKSPACE)

    def test_compiles(self):
        for relative in ('visual_prototype_v4/live_adapter.py',
                         'visual_prototype_v4/live_integration.py',
                         'unified_v4/workspace.py'):
            with self.subTest(relative=relative):
                src=(ROOT/relative).read_text(encoding='utf-8')
                compile(src, relative, 'exec')


if __name__ == '__main__':
    unittest.main()
