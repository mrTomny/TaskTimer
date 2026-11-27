"""Regression coverage for right-click on custom V4 task cards."""
from __future__ import annotations
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

from unified_v4.task_card_context import task_index_at_point

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = (ROOT / 'unified_v4/workspace.py').read_text(encoding='utf-8')

class Point:
    def __init__(self, x, y):
        self._x = x
        self._y = y
    def x(self): return self._x
    def y(self): return self._y

class Sidebar:
    def __init__(self, width=292, height=620, scroll=0, indices=None):
        self._width = width
        self._height = height
        self.scroll = scroll
        self.indices = list(indices if indices is not None else [0, 1, 2, 3, 4])
        self.tasks = [SimpleNamespace(id=str(i)) for i in range(12)]
    def width(self): return self._width
    def height(self): return self._height

class TaskContextMenu(unittest.TestCase):
    def test_same_card_selected_by_left_and_right_geometry(self):
        for width, step in [(216,87),(264,87),(292,96),(406,108)]:
            with self.subTest(width=width):
                sidebar = Sidebar(width=width)
                self.assertEqual(task_index_at_point(sidebar, Point(15,141)), 0)
                self.assertEqual(task_index_at_point(sidebar, Point(15,141+step+1)), 1)

    def test_outside_card_or_between_cards_no_menu(self):
        sidebar = Sidebar()
        for point in [(11,140), (5,165), (sidebar.width()-4,170),
                      (15,141+89), (15,sidebar.height()-5), (15,141+96*7)]:
            with self.subTest(point=point):
                self.assertIsNone(task_index_at_point(sidebar, Point(*point)))

    def test_scrolled_and_filtered_row_returns_real_model_index(self):
        sidebar = Sidebar(scroll=96*3, indices=[8,5,2,9,1])
        self.assertEqual(task_index_at_point(sidebar, Point(15,141)),9)
        self.assertEqual(task_index_at_point(sidebar, Point(15,141+96+4)),1)

    def test_scrolled_end_not_out_of_bounds(self):
        sidebar = Sidebar(scroll=96*4, indices=[2,4,6,8,10])
        self.assertEqual(task_index_at_point(sidebar, Point(15,151)),10)
        self.assertIsNone(task_index_at_point(sidebar, Point(15,250)))

    def test_real_menu_uses_existing_approved_style_and_selects_clicked_task(self):
        for token in (
            'home.sidebar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)',
            'home.sidebar.customContextMenuRequested.connect(sidebar_context_menu)',
            'index = task_index_at_point(sidebar, point)',
            'home.select_task(index)',
            'menu = make_v4_menu(sidebar)',
            'menu.exec(sidebar.mapToGlobal(point))',
            'current = home.task_repo.get_by_id(selected_id)',
        ):
            self.assertIn(token, WORKSPACE)

    def test_actions_use_existing_event_bus_and_v4_confirmations(self):
        for token in (
            'events.action_start_work.emit(current)',
            'home._confirm_success(current)',
            'events.action_reschedule_task.emit(current)',
            'home._confirm_complete(current)',
            'home._edit_task()',
            'home._add_check()',
            'events.action_screenshot.emit(current)',
            'events.action_change_color.emit(selected_id, color_actions[chosen])',
            'events.action_delete_task.emit(confirmed)',
            "dialog.exec() == QDialog.DialogCode.Accepted",
        ):
            self.assertIn(token, WORKSPACE)

    def test_no_production_or_database_mutation(self):
        ast.parse(WORKSPACE)
        for forbidden in ('TaskRepository(', 'sqlite3.connect(', 'os.remove(',
                          'tasks.db'):
            self.assertNotIn(forbidden, WORKSPACE)
        # Existing DEV-profile name in a READ-ONLY safety guard is not a write.
        self.assertIn('TaskTimer_TestSandbox', WORKSPACE)

if __name__ == '__main__':
    unittest.main()
