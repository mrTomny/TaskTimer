"""Static contracts for Deadline Toast TEST integration (no PyQt6 needed)."""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
HOST=(ROOT/'unified_v4/modal_host.py').read_text(encoding='utf-8')
SOURCE=(ROOT/'unified_v4/deadline_toast_integration.py').read_text(encoding='utf-8')
PREVIEW=ROOT/'visual_deadline_toast_v4/window.py'
MODEL=ROOT/'visual_deadline_toast_v4/demo_model.py'

class DeadlineToastIntegrationContracts(unittest.TestCase):
    def test_syntax(self):
        ast.parse(HOST); ast.parse(SOURCE)

    def test_test_guard(self):
        self.assertIn("not dev_root_allowed(root)", SOURCE)
        self.assertIn("getattr(parent, 'is_test_mode', False)", SOURCE)

    def test_preserves_approved_preview(self):
        self.assertEqual(hashlib.sha256(PREVIEW.read_bytes()).hexdigest(),
                         'c5a4fe0040c1e0ef36013d5fb1432176852eec243ad7056f38eb1fdd13eb259d')
        self.assertIn('setFixedSize(430, 260)', PREVIEW.read_text(encoding='utf-8'))

    def test_data_based_on_actual_task(self):
        for s in ("getattr(task, 'client'", "getattr(task, 'task'", "getattr(task, 'deadline'", 'overdue_minutes=overdue_minutes'):
            self.assertIn(s,SOURCE)
        self.assertIn('datetime.now(local_timezone)', SOURCE)

    def test_no_second_task_engine(self):
        for s in ('TaskRepository(', 'TaskService(', 'events.action_', 'save_settings(',
                  'NotificationService.stop_sound(', 'task.deadline =', 'task.status ='):
            self.assertNotIn(s,SOURCE)

    def test_approved_view_subclassed(self):
        self.assertIn('class V4DeadlineToastDialog(DeadlineToastPreview):', SOURCE)
        self.assertIn('super().__init__(state)', SOURCE)
        self.assertIn("badge.setText(ui_text('TEST MODE'))", SOURCE)

    def test_button_codes_unchanged(self):
        model=MODEL.read_text(encoding='utf-8')
        for s in ("'silence': 0", "'work': 1", "'reschedule': 3", "'postpone': 4"):
            self.assertIn(s,model)
        self.assertIn('self.done(ACTION_CODES[name])', SOURCE)

    def test_host_routes_to_approved_dialog(self):
        self.assertIn('from .deadline_toast_integration import V4DeadlineToastDialog', HOST)
        self.assertIn('dialog=V4DeadlineToastDialog(task,self)', HOST)
        self.assertNotIn('dialog=V4ExpiredDialog(task,self)',HOST)

    def test_host_keeps_original_actions(self):
        for s in ('NotificationService.stop_sound()',
                  'events.action_start_work.emit(task)',
                  'events.action_reschedule_task.emit(task)',
                  'self.snooze_one_hour(task)',
                  'if result == 0:', 'if result == 1:', 'elif result == 3:', 'elif result == 4:'):
            self.assertIn(s,HOST)

    def test_existing_timer_and_silent_close(self):
        self.assertIn('self._expiry_timer.start(15 * 60 * 1000)', SOURCE)
        self.assertIn('self._expiry_timer.timeout.connect(self.reject)', SOURCE)
        self.assertIn('self.finished.connect(self._expiry_timer.stop)', SOURCE)
        self.assertIn('self.done(ACTION_CODES[name])',SOURCE)

    def test_close_button_still_shared(self):
        self.assertIn('V4ChromeCloseButton', PREVIEW.read_text(encoding='utf-8'))
        self.assertIn("dialog.reject", PREVIEW.read_text(encoding='utf-8'))

    def test_no_production_changes(self):
        self.assertIn('class V4Host(', (ROOT/'unified_v4/host.py').read_text(encoding='utf-8'))

if __name__=='__main__': unittest.main()
