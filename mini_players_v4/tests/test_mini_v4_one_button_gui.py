import unittest,sys,tempfile
from pathlib import Path
from types import SimpleNamespace as NS
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
try:
 from PyQt6.QtWidgets import QWidget,QSystemTrayIcon
 from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
 from mini_players_v4.athena_live_status import AthenaTaskStatusV4
 QT=True
except ImportError:
 QT=False

@unittest.skipUnless(QT,'PyQt6 runtime unavailable')
class AthenaGuiSmoke(unittest.TestCase):
 def test_independent_athena_and_live_summary(self):
  app=ensure_qt_test_application()
  with tempfile.TemporaryDirectory() as folder:
   profile=Path(folder)/'TaskTimer_TestSandbox';profile.mkdir()
   class Host(QWidget):
    is_test_mode=True
    tz_offset=3
    def __init__(self):
     super().__init__();self.app_dir=str(profile)
   class Repo:
    def get_all(self):return [NS(id='active',task='Проверка 1С',status='В работе', time_spent=60,active_since=None,client='',subtasks=[])]
   class Home:
    def __init__(self):self.task_repo=Repo()
   host=Host();player=AthenaTaskStatusV4(Home(),host)
   try:
    self.assertIsNone(player.parentWidget())
    player.show();host.show();app.processEvents()
    host.hide();app.processEvents()
    self.assertTrue(player.isVisible())
    self.assertEqual(player._display().task_id,'active')
   finally:player.close();host.close()

if __name__=='__main__':unittest.main()
