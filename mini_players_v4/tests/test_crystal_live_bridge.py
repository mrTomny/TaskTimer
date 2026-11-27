import sys, unittest
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime,timedelta
from tabs.time_service import now
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from mini_players_v4.crystal_live_model import display_for_task

class CrystalLiveBridgeTests(unittest.TestCase):
    def test_empty(self):
        x=display_for_task(None)
        self.assertEqual(x.task_id,None)
        self.assertEqual(x.text,'--:--:--')
    def test_waiting(self):
        t=SimpleNamespace(id='1',task='Клиент',client='Иван',deadline=(now(3)+timedelta(hours=1)).replace(tzinfo=None),
                          agreed_deadline=None,status='Ожидание',time_spent=100,subtasks=[])
        x=display_for_task(t)
        self.assertEqual(x.name,'Клиент')
        self.assertEqual(x.progress_text,'—')
        self.assertIsNone(x.checklist_ratio)
        self.assertEqual(x.caption,'до начала')
    def test_checklist(self):
        t=SimpleNamespace(id='2',task='Проверка',client='',deadline=(now(3)+timedelta(hours=1)).replace(tzinfo=None),
                          agreed_deadline=None,status='Ожидание',time_spent=0,
                          subtasks=[{'completed':True},{'completed':False}])
        x=display_for_task(t)
        self.assertEqual(x.progress_text,'1/2')
        self.assertEqual(x.checklist_ratio,.5)
    def test_working(self):
        t=SimpleNamespace(id='3',task='Проверка',client='',deadline=datetime.now(),
                          agreed_deadline=(now(3)+timedelta(hours=1)).replace(tzinfo=None),status='В работе',
                          time_spent=120,active_since=(datetime.now()-timedelta(seconds=5)).strftime('%Y-%m-%d %H:%M:%S'),subtasks=[])
        x=display_for_task(t)
        self.assertEqual(x.caption,'в работе')
        self.assertTrue(x.spent.startswith('00:02:'))
    def test_no_gui_independent_timer(self):
        s=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertNotIn('QTimer(',s)
        self.assertIn('events.timer_tick.connect',s)
        self.assertNotIn('sqlite3',s)
    def test_original_graphics_untouched(self):
        s=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertIn('CrystalApprovedReferenceV4',s)
        self.assertNotIn('save(',s)
    def test_dev_guard(self):
        s=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertIn('TaskTimer_TestSandbox',s)
        self.assertIn('dev_root_allowed',s)
    def test_action_targets_rechecked(self):
        s=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertIn('str(task.id) != expected_id',s)
        self.assertIn('events.action_start_work.emit(fresh)',s)
        self.assertIn('events.action_mark_success.emit(fresh)',s)
    def test_menu_entry(self):
        s=(ROOT/'unified_v4/workspace.py').read_text(encoding='utf-8')
        self.assertIn('def open_crystal(self):',s)
        self.assertIn('Ctrl+Shift+C',s)

if __name__=='__main__':unittest.main()
