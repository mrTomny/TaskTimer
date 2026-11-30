"""Close glyph policy for EVERY V4 titlebar (no Qt needed for static checks).

The unchanged main/Calendar/Analytics/Settings/Archive/Athena painter close
button is already the reference. New compact modal windows must use the shared
V4ChromeCloseButton, not a native font X with a pressed/focus square.
"""
from __future__ import annotations
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = (
    'unified_v4/modals.py',
    'visual_templates_v4/window.py',
    'visual_bugreport_v4/window.py',
    'visual_calculator_v4/window.py',
    'visual_export_period_v4/window.py',
)
PAINTER_WINDOWS = (
    'visual_prototype_v4/panels.py',
    'visual_v4_chrome/titlebar.py',
)
THEMES = (
    'visual_templates_v4/theme.py',
    'visual_bugreport_v4/theme.py',
    'visual_calculator_v4/theme.py',
    'visual_export_period_v4/theme.py',
)


class CloseButtonConsistency(unittest.TestCase):
    def test_shared_close_glyph_has_main_dimensions(self):
        src=(ROOT/'visual_v4_chrome/close_button.py').read_text('utf-8')
        ast.parse(src)
        self.assertIn('GLYPH_SIZE = 19',src)
        self.assertIn('STROKE = 1.7',src)
        self.assertIn("COLOR = '#F5F2F3'",src)
        self.assertIn('painter.drawLine(QPointF(4, 4), QPointF(16, 16))',src)
        self.assertIn('painter.drawLine(QPointF(16, 4), QPointF(4, 16))',src)

    def test_never_draw_native_button_frame(self):
        src=(ROOT/'visual_v4_chrome/close_button.py').read_text('utf-8')
        self.assertIn('setFocusPolicy(Qt.FocusPolicy.NoFocus)',src)
        self.assertIn('setAutoDefault(False)',src)
        self.assertIn('setFlat(True)',src)
        self.assertNotIn('super().paintEvent(',src)
        self.assertIn('QPushButton#v4ChromeClose:hover',src)
        self.assertIn('QPushButton#v4ChromeClose:pressed',src)
        self.assertIn('QPushButton#v4ChromeClose:focus',src)

    def test_all_secondary_window_chrome_uses_same_component(self):
        for path in FILES:
            with self.subTest(path=path):
                src=(ROOT/path).read_text('utf-8')
                ast.parse(src)
                self.assertIn('from visual_v4_chrome.close_button import V4ChromeCloseButton',src)
                self.assertIn('V4ChromeCloseButton(',src)
                self.assertNotIn("QPushButton('×'",src)

    def test_no_old_hover_square_rules(self):
        for path in THEMES:
            with self.subTest(path=path):
                src=(ROOT/path).read_text('utf-8')
                self.assertNotIn('QPushButton#close',src)
                self.assertNotIn('QPushButton#exportClose',src)

    def test_main_painter_titlebars_intact(self):
        main=(ROOT/'visual_prototype_v4/panels.py').read_text('utf-8')
        shared=(ROOT/'visual_v4_chrome/titlebar.py').read_text('utf-8')
        self.assertIn("('close',w-39)",main)
        self.assertIn('MAIN_CONTROL_STROKE = 1.7',shared)
        self.assertIn("('close',QRectF(w-48,2,35,47))",shared)
        self.assertIn('self.host.close()',shared)

    def test_callbacks_keep_original_close_semantics(self):
        for rel,needle in (
            ('unified_v4/modals.py','V4ChromeCloseButton(self.window().reject'),
            ('visual_templates_v4/window.py','V4ChromeCloseButton(\n            window.reject'),
            ('visual_bugreport_v4/window.py','V4ChromeCloseButton(\n            host.reject'),
            ('visual_calculator_v4/window.py','V4ChromeCloseButton(\n            host.reject'),
            ('visual_export_period_v4/window.py','V4ChromeCloseButton(\n            parent.reject'),
        ):
            with self.subTest(file=rel):
                src=(ROOT/rel).read_text('utf-8')
                self.assertIn(needle.replace('\n','\n'),src)

if __name__=='__main__':unittest.main()
