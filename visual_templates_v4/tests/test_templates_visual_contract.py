"""Static and model-only tests (safe without Qt)."""
import ast
from pathlib import Path
import sys
import unittest

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent))
from visual_templates_v4.demo_data import (COLORS, DEMO_TEMPLATES, DemoTemplate,
                                           as_duration, search_templates, with_updates)


class TemplatesVisualContract(unittest.TestCase):
    def test_source_compiles(self):
        for src in PKG.glob('*.py'):
            compile(src.read_text(encoding='utf-8'), str(src), 'exec')

    def test_only_new_preview_module(self):
        window = (PKG / 'window.py').read_text(encoding='utf-8')
        launcher = (PKG / 'launcher.py').read_text(encoding='utf-8')
        for forbidden in ('from TaskTimer import', 'from tabs import', 'sqlite3',
                          'open(', 'TaskRepository(', 'DatabaseManager(',
                          'action_add_template.emit', 'action_delete_template.emit'):
            self.assertNotIn(forbidden, window + launcher)

    def test_actual_legacy_fields_preserved(self):
        src = (PKG / 'window.py').read_text(encoding='utf-8')
        for attr in ('name_input', 'task_input', 'hours_input', 'color_input'):
            self.assertIn(f'self.{attr}', src)

    def test_both_preview_windows_exist(self):
        tree = ast.parse((PKG / 'window.py').read_text(encoding='utf-8'))
        classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertTrue({'TemplateManagerPreview', 'TemplateEditPreview', 'TemplateDeletePreview'} <= classes)

    def test_dataset_local_and_immutable(self):
        self.assertEqual(len(DEMO_TEMPLATES), 7)
        self.assertTrue(all(isinstance(r, DemoTemplate) for r in DEMO_TEMPLATES))
        self.assertEqual(len({r.key for r in DEMO_TEMPLATES}), 7)

    def test_search_name_and_task(self):
        self.assertEqual(len(search_templates(DEMO_TEMPLATES, '1с')), 1)
        self.assertGreaterEqual(len(search_templates(DEMO_TEMPLATES, 'проверк')), 2)
        self.assertEqual(search_templates(DEMO_TEMPLATES, 'несуществующее'), [])

    def test_update_returns_new_record(self):
        original = DEMO_TEMPLATES[0]
        changed = with_updates(original, 'Другое', 'Новое', .5, 'Синий', '#3498db')
        self.assertEqual(original.name, 'Плановое обновление 1С')
        self.assertEqual(changed.name, 'Другое')
        self.assertEqual(changed.key, original.key)

    def test_colors_match_legacy_palette(self):
        self.assertEqual([name for name, _ in COLORS],
                         ['Без цвета', 'Красный', 'Оранжевый', 'Зелёный', 'Синий', 'Фиолетовый'])

    def test_duration_ru(self):
        self.assertEqual(as_duration(1.5), '1,5 ч')
        self.assertEqual(as_duration(2), '2 ч')

    def test_scroll_and_long_text(self):
        src = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('ScrollBarAlwaysOn', src)
        self.assertIn('setToolTip', src)
        self.assertIn('setWordWrap', src)

    def test_copper_and_amethyst_palette(self):
        theme = (PKG / 'theme.py').read_text(encoding='utf-8')
        self.assertIn('#E69B64', theme)
        self.assertIn('#A775DB', theme)

    def test_no_runtime_services(self):
        launcher = (PKG / 'launcher.py').read_text(encoding='utf-8')
        self.assertNotIn('TaskTimer_TestSandbox', launcher)
        self.assertNotIn('QTimer(', launcher)
        self.assertNotIn('load_settings', launcher)


if __name__ == '__main__':
    unittest.main()
