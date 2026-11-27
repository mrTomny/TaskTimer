"""Pure Python checks: demo contract, source structure, isolation."""
import ast
from pathlib import Path
import unittest

from visual_exit_v4.demo_model import DEMO_CHOICES, ExitDemoState

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'visual_exit_v4'


class ExitDemoContractTests(unittest.TestCase):
    def test_default_tray_available(self):
        self.assertTrue(ExitDemoState().tray_available)

    def test_default_has_warning(self):
        self.assertTrue(ExitDemoState().show_task_warning)

    def test_warning_requires_unfinished_tasks(self):
        self.assertFalse(ExitDemoState(incomplete_tasks=0).show_task_warning)

    def test_warning_respects_settings(self):
        self.assertFalse(ExitDemoState(show_exit_warning=False).show_task_warning)

    def test_zero_tasks_does_not_claim_warning(self):
        self.assertNotIn('остановятся', ExitDemoState(incomplete_tasks=0).task_hint)

    def test_negative_count_rejected(self):
        with self.assertRaises(ValueError):
            ExitDemoState(incomplete_tasks=-1)

    def test_tray_action_enabled_only_when_available(self):
        self.assertIn('tray', ExitDemoState().available_actions)
        self.assertNotIn('tray', ExitDemoState(tray_available=False).available_actions)

    def test_all_known_demo_choices(self):
        self.assertEqual(set(DEMO_CHOICES), {'tray', 'quit', 'cancel'})

    def test_choices_explicitly_demo(self):
        self.assertTrue(all(message.startswith('ДЕМО:') for message in DEMO_CHOICES.values()))

    def test_standalone_launcher(self):
        source = (MODULE / 'launcher.py').read_text(encoding='utf-8')
        self.assertIn('ExitVisualPreview(state)', source)
        self.assertNotIn('TaskTimer.py', source)

    def test_painted_close_button_standard(self):
        source = (MODULE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('from visual_v4_chrome.close_button import V4ChromeCloseButton', source)
        self.assertNotIn("QPushButton('×')", source)

    def test_approved_mark_reference(self):
        source = (MODULE / 'window.py').read_text(encoding='utf-8')
        self.assertIn("'approved_mark.png'", source)

    def test_no_real_services(self):
        forbidden = ('task_repo', 'save_settings(', 'QSystemTrayIcon', 'QApplication.quit',
                     'TaskTimer.main', 'sys.exit(', 'subprocess', 'webbrowser',
                     'sqlite3', 'requests', 'urllib', 'QApplication.clipboard(', 'cloud_manager')
        source = '\n'.join((MODULE / name).read_text(encoding='utf-8')
                           for name in ('window.py', 'launcher.py', 'demo_model.py'))
        self.assertTrue(all(token not in source for token in forbidden))

    def test_no_external_file_io_calls(self):
        tree = ast.parse((MODULE / 'window.py').read_text(encoding='utf-8'))
        names = {node.func.id for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertTrue(names.isdisjoint({'open', 'remove', 'unlink', 'write_text', 'exec'}))

    def test_3_button_captions_match_legacy(self):
        source = (MODULE / 'window.py').read_text(encoding='utf-8')
        for caption in ('Свернуть в трей', 'Закрыть полностью', 'Отмена'):
            self.assertIn(caption, source)

    def test_status_output_is_local(self):
        source = (MODULE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.status.setText(DEMO_CHOICES[action])', source)


if __name__ == '__main__':
    unittest.main()
