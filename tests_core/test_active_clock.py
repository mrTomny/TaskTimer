import unittest
from datetime import datetime,timedelta
from unittest.mock import patch
from tabs.models import Task
from tabs import time_service as clock


class ActiveClock(unittest.TestCase):
    def setUp(self):
        self.scope=patch.dict(clock._session_anchors,{},clear=True);self.scope.start();self.addCleanup(self.scope.stop)
        self.t=Task(status='В работе',time_spent=7,active_since=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    def test_manual_wall_clock_change_does_not_jump_elapsed(self):
        tick=[100.0]
        with patch.object(clock,'_elapsed_clock',side_effect=lambda:tick[0]):
            clock.register_active_clock(self.t,initial_elapsed=10)
            tick[0]=105
            real_now=clock.now(3)
            for jump in [timedelta(hours=8),timedelta(hours=-9)]:
                with patch.object(clock,'now',return_value=real_now+jump):
                    self.assertEqual(clock.calculate_dynamic_time(self.t,3)[0],22)

    def test_suspend_or_delayed_refresh_uses_full_elapsed_counter(self):
        tick=[10.0]
        with patch.object(clock,'_elapsed_clock',side_effect=lambda:tick[0]):
            clock.register_active_clock(self.t,initial_elapsed=0)
            tick[0]+=3600
            self.assertEqual(clock.calculate_dynamic_time(self.t,3)[0],3607)
            # Reading the other UI cannot start/reset an independent timer.
            clock.register_active_clock(self.t,initial_elapsed=0)
            self.assertEqual(clock.get_timer_state(self.t,3).seconds,3607)

    def test_new_active_since_cannot_reuse_old_session_anchor(self):
        clock.register_active_clock(self.t,initial_elapsed=100)
        self.t.active_since='2026-01-01 01:00:00'
        self.assertIsNone(clock.active_session_seconds(self.t))
