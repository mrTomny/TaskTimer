"""Contract checks for TEST-only rounded native window corners.

These tests are source-level and do not claim to verify Windows rendering.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'unified_v4' / 'window_corner_clip.py'
LAUNCHER = ROOT / 'unified_v4' / 'launcher.py'


class TestV4WindowCornerClip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = MODULE.read_text(encoding='utf-8')
        cls.launcher = LAUNCHER.read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.source)
        cls.launcher_tree = ast.parse(cls.launcher)

    def test_paint_radius_matches_host(self):
        host = (ROOT/'unified_v4'/'workspace.py').read_text(encoding='utf-8')
        self.assertIn('border-radius:14px', host)
        self.assertIn('V4_WINDOW_RADIUS = 14', self.source)

    def test_mask_is_native_region(self):
        self.assertIn('QRegion(path.toFillPolygon().toPolygon())', self.source)
        self.assertIn('host.setMask(', self.source)

    def test_resize_recomputes_region(self):
        self.assertIn('QEvent.Type.Resize', self.source)

    def test_show_updates_region(self):
        self.assertIn('QEvent.Type.Show', self.source)

    def test_maximized_corners_are_not_clipped(self):
        self.assertIn('QEvent.Type.WindowStateChange', self.source)
        self.assertIn('host.isMaximized()', self.source)
        self.assertIn('host.clearMask()', self.source)

    def test_installed_once_in_v4_test_launcher(self):
        self.assertEqual(self.launcher.count('install_window_corner_clip(win)'), 1)
        self.assertLess(self.launcher.index('install_window_corner_clip(win)'),
                        self.launcher.index('win.show()'))
        self.assertIn("not dev_root_allowed(root)", self.launcher)

    def test_no_changes_to_production_host_or_global_qss(self):
        self.assertNotIn('TaskTimer.py', self.source)
        self.assertNotIn('setStyleSheet', self.source)
        self.assertNotIn('WA_TranslucentBackground', self.source)


if __name__ == '__main__':
    unittest.main()
