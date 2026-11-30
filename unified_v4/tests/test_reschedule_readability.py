"""Static contracts for the V4 deadline field clipping correction.
These are not a substitute for Windows/PyQt6 rendering tests.
"""
from __future__ import annotations
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT/'secondary_ui.py').read_text(encoding='utf-8')
TREE = ast.parse(SOURCE)
CLASS = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
             and node.name == 'V4RescheduleDialog')
SEGMENT = ast.get_source_segment(SOURCE, CLASS)
PICKER = ast.get_source_segment(SOURCE, next(node for node in TREE.body
                          if isinstance(node, ast.ClassDef) and node.name == 'V4DatePickerDialog'))

class RescheduleReadabilityTests(unittest.TestCase):
    def test_compiles(self): compile(SOURCE, str(ROOT/'secondary_ui.py'), 'exec')
    def test_scope_is_local(self):
        self.assertIn('RESCHEDULE_FIELD_STYLE', SEGMENT)
        self.assertNotIn('RESCHEDULE_FIELD_STYLE', PICKER)
        self.assertNotIn('QApplication.setStyleSheet', SOURCE)
    def test_date_has_explicit_height(self):
        self.assertIn("setObjectName('v4RescheduleDate')", SEGMENT)
        self.assertIn('self.date_input.setFixedHeight(36)', SEGMENT)
        self.assertIn('QLineEdit#v4RescheduleDate {', SOURCE)
        self.assertIn('color:#F5F2F3', SOURCE)
    def test_time_has_explicit_height(self):
        self.assertIn("setObjectName('v4RescheduleTime')", SEGMENT)
        self.assertIn('self.time_input.setFixedHeight(36)', SEGMENT)
        self.assertIn('self.time_input.lineEdit().setFrame(False)', SEGMENT)
        self.assertIn('self.time_input.lineEdit().setTextMargins(0, 0, 0, 0)', SEGMENT)
        self.assertIn('QComboBox#v4RescheduleTime QLineEdit {', SOURCE)
    def test_window_keeps_compact_footprint(self):
        self.assertIn("'calendar', 492, 294", SEGMENT)
        self.assertNotIn('setFixedSize(', SEGMENT)
    def test_original_logic_preserved(self):
        for token in ('self.base_date_str', 'self.base_time_str',
                      'choose_v4_date', 'smart_parse_datetime(',
                      "return {'date': self.date_input.text().strip()",
                      'base + timedelta(hours=hours, days=days)'):
            self.assertIn(token, SEGMENT)
    def test_calendar_not_redesigned(self):
        self.assertIn('QGridLayout()', PICKER)
        self.assertIn('range(42)', PICKER)
        self.assertIn('V4_CALENDAR_STYLE', PICKER)
    def test_qt_elements_exact_contract(self):
        self.assertIn('self.time_input.setEditable(True)', SEGMENT)
        self.assertIn("self.date_input.setText(date_text)", SEGMENT)
        self.assertIn('self.accept()', SEGMENT)

if __name__=='__main__': unittest.main()
