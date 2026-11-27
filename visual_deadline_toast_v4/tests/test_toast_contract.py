"""No Qt required; inspect model and source isolation on any Python host."""
from pathlib import Path
import ast
import unittest

from visual_deadline_toast_v4.demo_model import (
    ACTION_CODES, DEMO_FEEDBACK, DeadlineDemoState, make_demo_state,
)

PACKAGE = Path(__file__).resolve().parents[1]
WINDOW_SOURCE = (PACKAGE / 'window.py').read_text(encoding='utf-8')
LAUNCHER_SOURCE = (PACKAGE / 'launcher.py').read_text(encoding='utf-8')


class DeadlineToastContract(unittest.TestCase):
    def test_work_code(self):
        self.assertEqual(ACTION_CODES['work'], 1)

    def test_silence_code(self):
        self.assertEqual(ACTION_CODES['silence'], 0)

    def test_postpone_code(self):
        self.assertEqual(ACTION_CODES['postpone'], 4)

    def test_reschedule_code(self):
        self.assertEqual(ACTION_CODES['reschedule'], 3)

    def test_demo_feedback_for_all_actions(self):
        self.assertEqual(set(DEMO_FEEDBACK), set(ACTION_CODES))

    def test_demo_feedback_labeled(self):
        self.assertTrue(all('ДЕМО' in message for message in DEMO_FEEDBACK.values()))

    def test_short_lateness(self):
        self.assertEqual(DeadlineDemoState(overdue_minutes=2).lateness, 'Просрочено: 2 мин')

    def test_hour_lateness(self):
        self.assertEqual(DeadlineDemoState(overdue_minutes=135).lateness, 'Просрочено: 2 ч 15 мин')

    def test_negative_duration_refused(self):
        with self.assertRaises(ValueError):
            DeadlineDemoState(overdue_minutes=-1)

    def test_three_states(self):
        for mode in ('standard', 'short', 'long'):
            self.assertTrue(make_demo_state(mode).title)

    def test_unknown_state_refused(self):
        with self.assertRaises(ValueError):
            make_demo_state('unsafe')

    def test_approved_close_component_used(self):
        self.assertIn('V4ChromeCloseButton', WINDOW_SOURCE)
        self.assertNotIn("QPushButton('×')", WINDOW_SOURCE)

    def test_approved_logo_used(self):
        self.assertIn('visual_prototype_v4', WINDOW_SOURCE)
        self.assertIn('approved_mark.png', WINDOW_SOURCE)

    def test_no_tasktimer_imports(self):
        for module in (WINDOW_SOURCE, LAUNCHER_SOURCE):
            tree = ast.parse(module)
            imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
            for node in imports:
                for name in ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                             else [node.module or '']):
                    self.assertFalse(name.startswith(('TaskTimer', 'tabs.', 'tasktimer_v4')))

    def test_no_real_io_or_timers(self):
        for source in (WINDOW_SOURCE, LAUNCHER_SOURCE):
            for forbidden in ('QTimer(', 'sqlite3', 'requests.', 'urllib.', 'open(',
                              'QSystemTrayIcon', 'NotificationService', 'QSoundEffect',
                              'clipboard()', 'start_timer(', 'reschedule_task('):
                self.assertNotIn(forbidden, source)

    def test_window_size_and_actions(self):
        self.assertIn('setFixedSize(430, 260)', WINDOW_SOURCE)
        for title in ('В работу', '+1 час', 'Перенести', 'Отключить звук'):
            self.assertIn(title, WINDOW_SOURCE)

    def test_titlebar_is_moveable(self):
        self.assertIn('mouseMoveEvent', WINDOW_SOURCE)

    def test_separate_launch_only(self):
        self.assertIn('DeadlineToastPreview(make_demo_state', LAUNCHER_SOURCE)
        self.assertNotIn('unified_v4.launcher', LAUNCHER_SOURCE)


if __name__ == '__main__':
    unittest.main()
