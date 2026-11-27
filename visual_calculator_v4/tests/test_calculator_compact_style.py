"""Compact styling contract; visual rendering requires Windows/PyQt6 review."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
UI = (ROOT / 'window.py').read_text(encoding='utf-8')
QSS = (ROOT / 'theme.py').read_text(encoding='utf-8')

class CalculatorCompactStyleTests(unittest.TestCase):
    def test_compact_window_dimensions(self):
        self.assertIn('self.resize(356, 465)', UI)
        self.assertIn('self.setMinimumSize(344, 452)', UI)

    def test_titlebar_height_reduced(self):
        self.assertIn('self.setFixedHeight(40)', UI)
        self.assertIn('painter.drawPixmap(10, 6, 27, 27, logo)', UI)

    def test_content_has_dense_spacing(self):
        self.assertIn('body.setSpacing(6)', UI)
        self.assertIn('keys.setHorizontalSpacing(5)', UI)
        self.assertIn('keys.setVerticalSpacing(5)', UI)

    def test_key_height_readability(self):
        self.assertIn('min-height:40px', QSS)
        self.assertIn("font:bold 16px 'Segoe UI'", QSS)

    def test_history_keeps_scrollable_widget(self):
        self.assertIn('QTextBrowser()', UI)
        self.assertIn('self.history_view.setMinimumHeight(44)', UI)
        self.assertIn('self.history_view.setMaximumHeight(62)', UI)

    def test_display_remains_large(self):
        self.assertIn('self.answer.setMinimumHeight(30)', UI)
        self.assertIn("font:bold 24px 'Segoe UI'", QSS)

    def test_approved_logo_and_palette(self):
        self.assertIn('approved_mark.png', UI)
        self.assertIn('#0B0D12', QSS)
        self.assertIn('#E69B64', QSS)

    def test_demo_only_no_integration(self):
        for blocked in ('from unified_v4', 'from TaskTimer', 'sqlite3', 'QSettings', 'webbrowser'):
            self.assertNotIn(blocked, UI)

    def test_no_changes_to_calculation_logic(self):
        tree = ast.parse(UI)
        names = {x.name for x in ast.walk(tree) if isinstance(x, ast.FunctionDef)}
        self.assertTrue({'evaluate', 'press_key', '_update_history'}.issubset(names))

if __name__ == '__main__':
    unittest.main()
