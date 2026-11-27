"""All tests run without importing or executing PyQt6; source isolation checks."""
from __future__ import annotations
import ast
from pathlib import Path
import unittest
from visual_task_confirm_v4.demo_model import (
    ConfirmationState, DEMO_CLIENT, DEMO_TASK, MODE_COMPLETE,
    MODE_SUCCESS, demo_feedback, make_state
)

MODULE = Path(__file__).resolve().parents[1]

class TestModel(unittest.TestCase):
    def test_success_mode(self):
        s = make_state('success')
        self.assertEqual(s.mode, MODE_SUCCESS)
        self.assertEqual(s.heading, 'Успешное выполнение')
        self.assertIn('этап', s.question)
    def test_complete_mode(self):
        s = make_state('complete')
        self.assertEqual(s.mode, MODE_COMPLETE)
        self.assertIn('завершённые', s.question)
        self.assertTrue(s.warning)
    def test_default(self):
        self.assertEqual(make_state().mode, MODE_SUCCESS)
    def test_both_titles(self):
        self.assertEqual(make_state().task_title, DEMO_TASK)
        self.assertEqual(make_state('complete').client, DEMO_CLIENT)
    def test_distinct_confirm_labels(self):
        self.assertNotEqual(make_state('success').primary_label,
                            make_state('complete').primary_label)
    def test_long_name(self):
        self.assertGreater(len(make_state(long_name=True).task_title),
                           len(make_state().task_title))
    def test_invalid_state_rejected(self):
        with self.assertRaises(ValueError):make_state('destructive')
    def test_immutable(self):
        s=make_state()
        with self.assertRaises(Exception):s.task_title='not allowed'
    def test_demo_feedback_confirm(self):
        self.assertIn('не изменены',demo_feedback('confirm'))
    def test_demo_feedback_cancel(self):
        self.assertIn('отменено',demo_feedback('cancel'))
    def test_unknown_action_rejected(self):
        with self.assertRaises(ValueError):demo_feedback('delete')

class TestVisualIsolation(unittest.TestCase):
    def test_files_parse(self):
        for name in ['launcher.py','window.py','theme.py','demo_model.py']:
            self.assertTrue((MODULE/name).exists())
            if name.endswith('.py'):ast.parse((MODULE/name).read_text(encoding='utf8'))
    def test_no_business_logic_imports(self):
        forbidden=('TaskTimer','tabs.','database','controller','repository','requests',
                   'socket','subprocess','sqlite3','cloud_manager','winreg')
        for name in ['launcher.py','window.py','demo_model.py']:
            tree=ast.parse((MODULE/name).read_text(encoding='utf8'))
            imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
            imports.extend(alias.name for n in ast.walk(tree)
                           if isinstance(n,ast.Import) for alias in n.names)
            self.assertFalse(any(i.startswith(forbidden) for i in imports),imports)
    def test_no_file_or_clipboard_writes(self):
        s=(MODULE/'window.py').read_text(encoding='utf8')
        for token in ['write_text(', 'write_bytes(', 'open(', 'clipboard(', 'QClipboard',
                      'os.remove(', 'unlink(', 'action_mark_success', 'action_complete_task']:
            self.assertNotIn(token,s)
    def test_shared_approved_close_button(self):
        s=(MODULE/'window.py').read_text(encoding='utf8')
        self.assertIn('V4ChromeCloseButton',s)
        self.assertNotIn("QPushButton('×')",s)
    def test_approved_logo(self):
        s=(MODULE/'window.py').read_text(encoding='utf8')
        self.assertIn('approved_mark.png',s)
    def test_all_actions_are_demo_local(self):
        s=(MODULE/'window.py').read_text(encoding='utf8')
        self.assertIn('self.status.setText(demo_feedback(choice))',s)
        self.assertNotIn('events.',s)
    def test_launcher_safe_switches(self):
        s=(MODULE/'launcher.py').read_text(encoding='utf8')
        self.assertIn("choices=['success', 'complete']",s)
        self.assertIn("parser.add_argument('--long'",s)
    def test_compact_geometry(self):
        s=(MODULE/'window.py').read_text(encoding='utf8')
        self.assertIn('setFixedWidth(432)',s)
        self.assertIn('304 if self.demo.mode',s)
        self.assertIn('279 if self.demo.mode',s)
    def test_text_contrast_tokens(self):
        s=(MODULE/'theme.py').read_text(encoding='utf8')
        self.assertIn('#F3F1F2',s)
        self.assertIn('#915A3B',s)
    def test_no_unified_v4_reference(self):
        for name in ['launcher.py','window.py','demo_model.py']:
            self.assertNotIn('unified_v4', (MODULE/name).read_text(encoding='utf8'))

if __name__=='__main__': unittest.main()
