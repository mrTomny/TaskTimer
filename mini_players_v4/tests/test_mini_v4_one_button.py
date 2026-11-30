import unittest
from datetime import timedelta
from types import SimpleNamespace as NS
from pathlib import Path
from unittest.mock import patch
from tabs.time_service import now
from mini_players_v4.task_focus import select_focus_task
from unified_v4 import settings_live_access as access

ROOT=Path(__file__).resolve().parents[2]

def task(id, status, deadline=None):
    return NS(id=id, status=status, deadline=deadline)

class FocusAndSettingsTests(unittest.TestCase):
    def test_working_over_future_and_order(self):
        f=now(3)
        tasks=[task('later','Ожидание',f+timedelta(minutes=3)),task('active','В работе'), task('soon','Ожидание',f+timedelta(minutes=1))]
        self.assertEqual(select_focus_task(tasks,3,current=f).id,'active')
    def test_closest_future_not_list_order(self):
        f=now(3)
        tasks=[task('later','Ожидание',f+timedelta(hours=5)),task('near','Ожидание',f+timedelta(minutes=5)),task('done','Завершено',f+timedelta(minutes=1))]
        self.assertEqual(select_focus_task(tasks,3,current=f).id,'near')
    def test_overdue_fallback_and_empty(self):
        f=now(3)
        self.assertEqual(select_focus_task([task('old','Время вышло',f-timedelta(days=2)),task('new','Ожидание',f-timedelta(minutes=2))],3,current=f).id,'new')
        self.assertIsNone(select_focus_task([task('done','Завершено'),task('missing','Ожидание')],3,current=f))
    def test_choice_validation(self):
        self.assertEqual(access._validated_setting('v4_mini_player_kind','crystal'),('v4_mini_player_kind','crystal'))
        self.assertEqual(access._validated_setting('v4_mini_player_kind','athena'),('v4_mini_player_kind','athena'))
        for x in ('circular','vinyl','hourglass',None,0):
            with self.assertRaises(ValueError):access._validated_setting('v4_mini_player_kind',x)
    def test_approved_art_not_rewritten(self):
        s=(ROOT/'mini_players_v4/athena_live_status.py').read_text('utf-8')
        self.assertIn('AthenaApprovedReferenceV4',s)
        self.assertNotIn('QPixmap.save',s)
        self.assertNotIn('sqlite3',s)
    def test_one_button_and_tray(self):
        ws=(ROOT/'unified_v4/workspace.py').read_text('utf-8')
        top=(ROOT/'visual_prototype_v4/panels.py').read_text('utf-8')
        self.assertIn('self.titlebar.on_mini_player = self.launch_mini_player',ws)
        self.assertIn('widget.hide_main()',ws)
        self.assertIn('self._host.hide()', (ROOT/'mini_players_v4/crystal_live.py').read_text('utf-8'))
        self.assertIn('МИНИ-ПЛЕЕР',top)

if __name__=='__main__':unittest.main()
