"""Pure-model and static safety checks; no Qt installation required."""
import ast
import sys
from pathlib import Path
import unittest

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent))
from visual_bugreport_v4.demo_data import SYSTEM, EXAMPLE, DemoSystemInfo, format_issue


class VisualBugReportContract(unittest.TestCase):
    def test_source_compiles(self):
        for path in PKG.glob('*.py'):
            compile(path.read_text(encoding='utf-8'), str(path), 'exec')

    def test_preserves_legacy_fields(self):
        src = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.desc_input', src)
        self.assertIn('ТЕХНИЧЕСКАЯ ИНФОРМАЦИЯ', src)
        self.assertIn('format_issue', src)

    def test_standalone_windows(self):
        tree = ast.parse((PKG / 'window.py').read_text(encoding='utf-8'))
        classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
        self.assertIn('BugReportVisualPreview', classes)
        self.assertIn('LocalReportPreview', classes)

    def test_system_values_fictitious(self):
        self.assertIsInstance(SYSTEM, DemoSystemInfo)
        self.assertIn('ДЕМО', SYSTEM.platform)
        self.assertIn('ДЕМО', SYSTEM.architecture)

    def test_format_issue_description(self):
        result = format_issue('Нажал на кнопку')
        self.assertIn('Нажал на кнопку', result)
        self.assertIn('**Описание проблемы:**', result)

    def test_format_issue_blank(self):
        self.assertIn('Без описания', format_issue('  '))

    def test_format_issue_all_technical_fields(self):
        result = format_issue('тест')
        self.assertIn(SYSTEM.app_version, result)
        self.assertIn(SYSTEM.platform, result)
        self.assertIn(SYSTEM.architecture, result)

    def test_legacy_report_blocks(self):
        text = format_issue('ошибка')
        self.assertIn('**Системная информация:**', text)
        self.assertIn('```text\n', text)
        self.assertTrue(text.endswith('```'))

    def test_user_input_not_mutated(self):
        original = '   Я описал ошибку    '
        self.assertIn('Я описал ошибку', format_issue(original))
        self.assertEqual(original, '   Я описал ошибку    ')

    def test_multiline_example(self):
        self.assertGreaterEqual(EXAMPLE.count('\n'), 3)
        self.assertIn('Ожидаемый результат', EXAMPLE)

    def test_no_legacy_ui_imports(self):
        text = '\n'.join((PKG / p).read_text(encoding='utf-8') for p in ('window.py', 'launcher.py'))
        for token in ('from tabs.', 'from TaskTimer', 'from unified_v4', 'sqlite3', 'webbrowser',
                      'requests', 'urllib.request', 'QApplication.clipboard', 'QDesktopServices',
                      'platform.system(', 'subprocess', 'TaskTimer_TestSandbox'):
            self.assertNotIn(token, text)

    def test_no_external_resource_action(self):
        source = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertNotIn('setOpenExternalLinks(True)', source)
        self.assertNotIn('open_github', source)

    def test_local_preview_only(self):
        source = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('LocalReportPreview(format_issue(self.desc_input.toPlainText()), self)', source)
        self.assertIn('self.preview.exec()', source)

    def test_input_readable_scrollable(self):
        source = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('setVerticalScrollBarPolicy', source)
        self.assertIn('QTextEdit', source)
        self.assertIn('setPlainText', source)
        self.assertIn('setLineWrapMode', source)

    def test_brand_mark_is_original(self):
        source = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('visual_prototype_v4', source)
        self.assertIn('approved_mark.png', source)

    def test_theme_contains_approved_palette(self):
        theme = (PKG / 'theme.py').read_text(encoding='utf-8')
        for color in ('#0B0D12', '#E69B64', '#A775DB'):
            self.assertIn(color, theme)

    def test_uses_own_launcher(self):
        src = (PKG / 'launcher.py').read_text(encoding='utf-8')
        self.assertIn('BugReportVisualPreview()', src)
        self.assertNotIn('TaskTimer.py', src)

    def test_editable_demo_content(self):
        src = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('put_example', src)
        self.assertIn('self.desc_input.clear', src)
        self.assertIn('self.prepare_button.setEnabled', src)


if __name__ == '__main__':
    unittest.main()
