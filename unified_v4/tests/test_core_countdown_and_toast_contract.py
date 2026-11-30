"""Countdown and notification test contracts for V4 live presentation."""
import ast
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]

class CoreCountdownContract(unittest.TestCase):
    def test_syntax(self):
        for name in (
            'visual_prototype_v4/live_adapter.py',
            'visual_prototype_v4/live_integration.py',
            'visual_prototype_v4/panels.py',
            'unified_v4/deadline_toast_integration.py',
            'unified_v4/notification_smoke.py',
        ):
            ast.parse((ROOT/name).read_text(encoding='utf-8'))
    def test_single_source(self):
        src=(ROOT/'visual_prototype_v4/live_adapter.py').read_text(encoding='utf-8')
        self.assertIn('get_timer_state(task, tz_offset)',src)
        self.assertIn("'waiting': 'ДО НАЧАЛА'",src)
        self.assertIn("'expired': 'ВРЕМЯ ВЫШЛО'",src)
        self.assertIn("'Время вышло': 'Просрочено'",src)
    def test_live_tick_reuses_event_bus(self):
        src=(ROOT/'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')
        self.assertIn('view_task(t, tz_offset=self.main_win.tz_offset)',src)
        self.assertIn('history_rows(task,limit=None,tz_offset=self.main_win.tz_offset)',src)
        self.assertIn('events.timer_tick.connect(self._tick)',src)
    def test_main_and_list_show_countdown(self):
        src=(ROOT/'visual_prototype_v4/panels.py').read_text(encoding='utf-8')
        self.assertIn('task.timer_caption',src)
        self.assertGreaterEqual(src.count('task.timer_display'),2)
    def test_notification_always_on_top(self):
        src=(ROOT/'unified_v4/deadline_toast_integration.py').read_text(encoding='utf-8')
        self.assertIn('Qt.WindowType.WindowStaysOnTopHint',src)
        self.assertIn('Qt.WindowType.Tool',src)
        self.assertIn('QApplication.screenAt(QCursor.pos())',src)
        self.assertIn('self.activateWindow()',src)
    def test_smoke_does_not_write_or_send(self):
        src=(ROOT/'unified_v4/notification_smoke.py').read_text(encoding='utf-8')
        self.assertIn('SimpleNamespace(',src)
        for forbidden in ('task_repo','DatabaseManager','NotificationService.play_sound',
                          'events.action_', 'requests.post'):
            self.assertNotIn(forbidden,src)

if __name__ == '__main__': unittest.main()
