"""Stable source-level navigation contracts for the approved seven V4 sections.

The workspace owns its existing routes; tests must follow these definitions
instead of assuming obsolete rail positions from earlier visual prototypes.
No PyQt6 or Windows desktop is needed to execute this contract.
"""
from __future__ import annotations

import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_FILE = ROOT / 'unified_v4' / 'workspace.py'

NAV_ORDER = ('home', 'notes', 'analytics', 'calendar', 'archive', 'athena', 'settings')


def assignment(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError('Required top-level assignment is missing: ' + name)


class SevenSectionNavigationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKSPACE_FILE.read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.source)
        cls.nav_routes = assignment(cls.tree, 'NAV_ROUTES')
        cls.routes = assignment(cls.tree, 'ROUTES')
        cls.nav_labels = assignment(cls.tree, 'NAV_LABELS')

    def test_seven_unique_navigation_buttons(self):
        self.assertEqual(self.nav_routes, NAV_ORDER)
        self.assertEqual(len(set(self.nav_routes)), 7)

    def test_one_screen_per_navigation_button(self):
        self.assertEqual(len(self.routes), 7)
        self.assertEqual(set(self.routes), set(self.nav_routes))

    def test_labels_follow_navigation_order(self):
        self.assertEqual(len(self.nav_labels), len(self.nav_routes))
        self.assertEqual(self.nav_labels[1], 'Личные заметки')
        self.assertEqual(self.nav_labels[5], 'Хрона')

    def test_active_index_matches_click_index(self):
        workspace = next(n for n in self.tree.body if isinstance(n, ast.ClassDef)
                         and n.name == 'UnifiedWorkspaceV4')
        method = next(n for n in workspace.body if isinstance(n, ast.FunctionDef)
                      and n.name == '_update_selected_rail')
        mappings = [n.value for n in ast.walk(method)
                    if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Dict)]
        self.assertEqual(len(mappings), 1)
        active = ast.literal_eval(mappings[0])
        self.assertEqual(active, {route: i for i, route in enumerate(self.nav_routes)})

    def test_rail_navigation_uses_same_route_order(self):
        self.assertIn('route = NAV_ROUTES[index]', self.source)
        self.assertIn('self.rail.choose = self._navigate_from_index', self.source)

    def test_notes_route_flushes_on_close_and_navigation(self):
        self.assertIn("'notes': PersonalNotesUnifiedV4(controller)", self.source)
        self.assertGreaterEqual(self.source.count("self.screens['notes'].flush_pending()"), 2)

    def test_shortcuts_include_personal_notes(self):
        self.assertIn("('Alt+7', lambda: self.open_route('notes'))", self.source)
        self.assertIn("('Alt+5', lambda: self.open_route('athena'))", self.source)


if __name__ == '__main__':
    unittest.main()
