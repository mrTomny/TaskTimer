"""Standalone demo contract. Can run without PyQt6; no real export is allowed."""
import ast
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual_export_period_v4.demo_model import PreviewRange, recent_month


class ExportPeriodContract(unittest.TestCase):
    def setUp(self):
        self.directory = Path(__file__).resolve().parents[1]
        self.code = (self.directory / 'window.py').read_text(encoding='utf-8')
        self.launcher = (self.directory / 'launcher.py').read_text(encoding='utf-8')

    def test_previous_month(self):
        self.assertEqual(recent_month(date(2026, 11, 5)).start, date(2026, 10, 5))

    def test_month_end_clamp(self):
        self.assertEqual(recent_month(date(2026, 3, 31)).start, date(2026, 2, 28))

    def test_leap_year(self):
        self.assertEqual(recent_month(date(2024, 3, 31)).start, date(2024, 2, 29))

    def test_january_year_boundary(self):
        self.assertEqual(recent_month(date(2026, 1, 15)).start, date(2025, 12, 15))

    def test_equal_dates_valid(self):
        self.assertEqual(PreviewRange(date(2026, 11, 5), date(2026, 11, 5)).days, 1)

    def test_reversed_dates_invalid(self):
        x = PreviewRange(date(2026, 11, 6), date(2026, 11, 5))
        self.assertFalse(x.valid)
        self.assertEqual(x.days, 0)

    def test_iso_contract(self):
        self.assertEqual(PreviewRange(date(2026, 10, 5), date(2026, 11, 5)).export_values,
                         ('2026-10-05', '2026-11-05'))

    def test_date_caption(self):
        self.assertEqual(PreviewRange(date(2026, 10, 5), date(2026, 11, 5)).caption,
                         '05.10.2026 — 05.11.2026')

    def test_main_window_standalone(self):
        self.assertIn('class ExportPeriodVisualPreview(QDialog)', self.code)
        self.assertIn('ExportPeriodVisualPreview()', self.launcher)

    def test_display_format_is_readable(self):
        self.assertIn("setDisplayFormat('dd.MM.yyyy')", self.code)
        self.assertIn('setMinimumHeight(35)', self.code)

    def test_calendar_popup(self):
        self.assertIn('setCalendarPopup(True)', self.code)

    def test_invalid_range_disables_export(self):
        self.assertIn('self.export_button.setEnabled(False)', self.code)

    def test_demo_button_has_no_io(self):
        code = ast.parse(self.code)
        cls = next(n for n in code.body if isinstance(n, ast.ClassDef) and n.name == 'ExportPeriodVisualPreview')
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'show_selection')
        calls = [node.func for node in ast.walk(fn) if isinstance(node, ast.Call)]
        self.assertTrue(all(not (isinstance(n, ast.Name) and n.id in ('open','exec','eval')) for n in calls))
        self.assertNotIn('subprocess', self.code)
        self.assertNotIn('requests', self.code)

    def test_no_settings_or_database(self):
        self.assertNotIn('sqlite3', self.code)
        self.assertNotIn('TaskTimer.py', self.code)
        self.assertNotIn('settings.json', self.code)

    def test_original_approved_asset(self):
        self.assertIn("'visual_prototype_v4' / 'assets' / 'approved_mark.png'", self.code)


if __name__ == '__main__':
    unittest.main()
