"""Regression: the integrated V4 notes page must not call QTabBar.clear()."""
import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'personal_notes_integration.py'


class TestPersonalNotesTabBarStartup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.source)

    def test_invalid_qtabbar_clear_not_called(self):
        calls = [n for n in ast.walk(self.tree) if isinstance(n, ast.Call)]
        self.assertFalse(any(
            isinstance(c.func, ast.Attribute) and c.func.attr == 'clear'
            and isinstance(c.func.value, ast.Attribute)
            and isinstance(c.func.value.value, ast.Name)
            and c.func.value.value.id == 'self'
            and c.func.value.attr == 'tabs'
            for c in calls
        ))

    def test_correct_tab_removal_api(self):
        self.assertIn('self.tabs.removeTab(', self.source)
        self.assertIn('while self.tabs.count():', self.source)

    def test_signals_restored(self):
        self.assertIn('previous_signal_state = self.tabs.blockSignals(True)', self.source)
        self.assertIn('self.tabs.blockSignals(previous_signal_state)', self.source)

    def test_unified_test_profile_guard_unchanged(self):
        self.assertIn("not dev_root_allowed(Path(__file__).resolve().parents[1])", self.source)
        self.assertIn("Path(get_app_dir()).name != 'TaskTimer_TestSandbox'", self.source)

    def test_existing_note_controller_used(self):
        self.assertIn('ExistingNotesAdapter(controller.get_notes)', self.source)
        self.assertIn('events.action_update_note_content.emit', self.source)


if __name__ == '__main__':
    unittest.main()
