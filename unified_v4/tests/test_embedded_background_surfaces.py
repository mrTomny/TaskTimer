"""V4 embedded dark surface regression contracts, without Qt runtime.

Ensure local scroll viewports paint graphite; no business data or sizing touched.
"""
import ast
import pathlib
import unittest

FILE = pathlib.Path(__file__).resolve().parents[1] / 'workspace.py'
SOURCE = FILE.read_text(encoding='utf-8')

class EmbeddedBackgroundContracts(unittest.TestCase):
    def test_compiles(self):
        compile(SOURCE, str(FILE), 'exec')
        ast.parse(SOURCE)

    def test_calendar_scroller_is_locally_painted(self):
        self.assertIn("self._align_scroll_surface(page.detail.scroll, '#20222B')", SOURCE)
        self.assertIn('page.detail.setStyleSheet(', SOURCE)
        self.assertIn("QFrame#detail { background:#20222B", SOURCE)
        self.assertIn('page.setStyleSheet(CALENDAR_STYLE)', SOURCE)

    def test_settings_scroller_is_locally_painted(self):
        self.assertIn("self._align_scroll_surface(page.scroller, '#1B1D26')", SOURCE)
        self.assertNotIn("self.screens['settings'].state.set_value", SOURCE)

    def test_viewport_canvas_and_scroll_are_styled(self):
        self.assertIn("viewport.setObjectName('v4EmbeddedScrollViewport')", SOURCE)
        self.assertIn("canvas.setObjectName('v4EmbeddedScrollCanvas')", SOURCE)
        self.assertIn('QScrollArea {{ background-color:', SOURCE)
        self.assertIn('QWidget#v4EmbeddedScrollCanvas', SOURCE)

    def test_home_editor_only_no_global_palette(self):
        self.assertIn("self.screens['home'].notes.text", SOURCE)
        self.assertIn("existing.replace('background:#151922', 'background:#1B1D26')", SOURCE)
        self.assertNotIn('QApplication.setStyleSheet(', SOURCE)

    def test_still_test_only_but_standalone_unchanged(self):
        self.assertIn('load_test_archive_records(self.main_win, self.task_repo)', SOURCE)
        self.assertIn("'notes': PersonalNotesUnifiedV4(controller)", SOURCE)
        self.assertIn("'calendar': CalendarLiveV4(task_repo, main_win)", SOURCE)
        self.assertIn("'settings': SettingsLiveV4(main_win)", SOURCE)

if __name__ == '__main__':
    unittest.main()
