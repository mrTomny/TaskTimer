"""Pure-source regression checks for compact Exit Choice V4 visual stage."""
from pathlib import Path
import ast
import unittest

ROOT=Path(__file__).resolve().parents[2]
WINDOW=(ROOT/'visual_exit_v4/window.py').read_text(encoding='utf-8')
THEME=(ROOT/'visual_exit_v4/theme.py').read_text(encoding='utf-8')

class ExitCompactStyleTests(unittest.TestCase):
    def test_window_dimensions(self):
        self.assertIn('self.setFixedWidth(424)', WINDOW)
        self.assertIn('self.setFixedHeight(276 if self.demo.show_task_warning else 242)', WINDOW)

    def test_approved_chrome_standard(self):
        self.assertIn('V4ChromeCloseButton(', WINDOW)
        self.assertNotIn("QPushButton('×')", WINDOW)

    def test_all_three_decisions_preserved(self):
        for caption in ('Свернуть в трей','Закрыть полностью','Отмена'):
            self.assertIn(caption,WINDOW)

    def test_warning_remains_available(self):
        self.assertIn('if self.demo.show_task_warning:',WINDOW)
        self.assertIn('self.demo.task_hint',WINDOW)

    def test_font_stays_legible(self):
        self.assertIn("QLabel {",THEME)
        self.assertIn('font-size: 12px;',THEME)
        self.assertIn('QLabel#exitHeading { font-size: 16px;',THEME)
        self.assertNotIn('font-size: 8px;',THEME)

    def test_visual_only_actions(self):
        self.assertIn('self.status.setText(DEMO_CHOICES[action])',WINDOW)
        for forbidden in ('QApplication.quit(', 'QSystemTrayIcon(', 'save_settings(', 'sys.exit(', 'subprocess.'):
            self.assertNotIn(forbidden,WINDOW)

    def test_syntax(self):
        ast.parse(WINDOW)
        ast.parse(THEME)

    def test_compact_padding(self):
        self.assertIn('content.setContentsMargins(12, 8, 12, 8)',WINDOW)
        self.assertIn('content.setSpacing(6)',WINDOW)

if __name__=='__main__':
    unittest.main()
