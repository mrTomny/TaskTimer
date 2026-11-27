"""Regression: Unified V4 navigation rail has no inactive footer sparkle."""
from pathlib import Path
import ast
import unittest

SOURCE = Path(__file__).resolve().parents[2] / 'visual_prototype_v4' / 'panels.py'


class TestNavigationRailFooter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.source)
        cls.nav = next(n for n in cls.tree.body if isinstance(n, ast.ClassDef) and n.name == 'NavigationRail')
        cls.paint = next(n for n in cls.nav.body if isinstance(n, ast.FunctionDef) and n.name == 'paintEvent')
        cls.items = next(n.value for n in cls.nav.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'ITEMS' for t in n.targets))

    def test_navigation_retains_all_seven_sections(self):
        self.assertEqual(len(ast.literal_eval(self.items)), 7)

    def test_athena_retains_its_main_navigation_icon(self):
        names = [p[0] for p in ast.literal_eval(self.items)]
        self.assertEqual(names.count('sparkle'), 1)

    def test_inactive_footer_star_not_drawn(self):
        # The actionable Athena item is painted via icon(p, name, ...)
        # and must remain. Only the explicit footer sparkle is forbidden.
        for node in ast.walk(self.paint):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'icon':
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    self.assertNotEqual(node.args[1].value, 'sparkle')

    def test_footer_separator_not_drawn(self):
        for node in ast.walk(self.paint):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'line':
                args = ast.get_source_segment(self.source, node) or ''
                self.assertNotIn('h-65', args)

    def test_painter_still_ends_and_navigation_hit_targets_remain(self):
        body = ast.get_source_segment(self.source, self.paint) or ''
        self.assertIn('p.end()', body)
        self.assertIn('self.hit(x,y,side,side,lambda n=i:self.choose(n),label)', body)


if __name__ == '__main__':
    unittest.main()
