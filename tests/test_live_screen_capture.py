"""Static regression checks for transparent live screen-region selection."""
import ast
import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'tabs' / 'components.py').read_text(encoding='utf-8')
TREE = ast.parse(SOURCE)
CLAZZ = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == 'SnippingWidget')
METHODS = {node.name: node for node in CLAZZ.body if isinstance(node, ast.FunctionDef)}

def section(name):
    node = METHODS[name]
    return ast.get_source_segment(SOURCE, node)

class LiveCaptureTests(unittest.TestCase):
    def test_translucent_window_not_static_pixmap(self):
        self.assertIn('WA_TranslucentBackground', section('__init__'))
        self.assertNotIn('grabWindow(', section('__init__'))
        self.assertNotIn('original_pixmap', SOURCE)

    def test_live_selection_paints_without_screen_grab(self):
        code = section('paintEvent')
        self.assertIn('CompositionMode_Clear', code)
        self.assertNotIn('grabWindow(', code)

    def test_mouse_release_hides_before_scheduled_capture(self):
        node = METHODS['mouseReleaseEvent']
        calls = [c for c in ast.walk(node) if isinstance(c, ast.Call)]
        hide_lines = [c.lineno for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == 'hide']
        timer_lines = [c.lineno for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == 'singleShot']
        self.assertTrue(hide_lines and timer_lines)
        self.assertLess(min(hide_lines), min(timer_lines))

    def test_capture_after_hide_only(self):
        self.assertIn('grabWindow(0)', section('_capture_after_hide'))
        self.assertIn('desktop.copy(selection)', section('_capture_after_hide'))
        self.assertIn('painter.end()', section('_capture_after_hide'))

    def test_existing_saving_and_callback_unchanged(self):
        code = section('_capture_after_hide')
        self.assertIn('QFileDialog.getSaveFileName', code)
        self.assertIn("'Сохранить скриншот'", code)
        self.assertIn('capture.save(file_path)', code)
        self.assertIn('self._finish(file_path_saved)', code)
        self.assertIn('self.on_capture_callback(file_path)', section('_finish'))

    def test_cancel_and_single_callback(self):
        self.assertIn('Key_Escape', section('keyPressEvent'))
        self.assertIn('self._finish(None)', section('keyPressEvent'))
        self.assertIn('if self._completed:', section('_finish'))

    def test_multiple_monitors_and_negative_coordinates_supported(self):
        code = section('__init__') + section('_capture_after_hide')
        self.assertIn('geometry.united(screen.geometry())', code)
        self.assertIn('self._virtual_geometry.topLeft()', code)

if __name__ == '__main__':
    unittest.main()
