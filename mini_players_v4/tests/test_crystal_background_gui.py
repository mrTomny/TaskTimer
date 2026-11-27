import sys, unittest, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
try:
 from PyQt6.QtWidgets import QWidget
 from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
 from mini_players_v4.crystal_live import CrystalLiveV4
 QT=True
except ImportError: QT=False

@unittest.skipUnless(QT,'PyQt6 runtime unavailable in build environment')
class IndependentWindowQtSmoke(unittest.TestCase):
 def test_main_hidden_crystal_stays_visible_and_switch_task(self):
  from types import SimpleNamespace
  app=ensure_qt_test_application()
  self.temp=tempfile.TemporaryDirectory()
  profile=Path(self.temp.name)/'TaskTimer_TestSandbox'
  profile.mkdir()
  class Host(QWidget):
   is_test_mode=True
   tz_offset=3
   def __init__(self):super().__init__();self.app_dir=str(profile)
  class Repo:
   def __init__(self):self.tasks=[SimpleNamespace(id='one',task='Test 1',status='Ожидание',client='',time_spent=0,subtasks=[]),SimpleNamespace(id='two',task='Test 2',status='Ожидание',client='',time_spent=0,subtasks=[])]
   def get_all(self):return self.tasks
  class Home:
   def __init__(self):self.task_repo=Repo()
   def get_current_task(self):return self.task_repo.tasks[0]
  host=Host();home=Home()
  win=CrystalLiveV4(home,host)
  try:
   self.assertIsNone(win.parentWidget())
   win.show();host.show();app.processEvents()
   host.hide();app.processEvents()
   self.assertTrue(win.isVisible(),'Hide of host must not hide independent Crystal')
   win.select_task_by_id('two')
   self.assertEqual(win._display().task_id,'two')
   self.assertEqual(win._selected_task_id,'two')
   win.save_state()
   self.assertTrue((profile/'mini_players_v4'/'crystal_window.json').exists())
  finally:
   win.close();host.close();self.temp.cleanup()

if __name__=='__main__':unittest.main()
