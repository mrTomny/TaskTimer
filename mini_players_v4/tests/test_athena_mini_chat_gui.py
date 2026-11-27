"""Native GUI smoke: approved art, parentless dialog, real-input/deterministic summary."""
import sys, tempfile, unittest
from tabs.time_service import now
from pathlib import Path
from types import SimpleNamespace as NS
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    QT=True
except ImportError:
    QT=False

@unittest.skipUnless(QT,'PyQt6 runtime unavailable')
class AthenaChatGuiSmoke(unittest.TestCase):
    def test_athena_dialog_with_hidden_main_and_real_today(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('requires installed DEV root')
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as folder:
            profile=Path(folder)/'TaskTimer_TestSandbox';profile.mkdir()
            class Repo:
                def get_all(self):
                    return [NS(task='Тестовая задача 1С',client='Тест',status='В работе',
                               id='t1',deadline=now(3),agreed_deadline=None,
                               subtasks=[],time_spent=0,active_since=None)]
            class Host(QWidget):
                is_test_mode=True
                tz_offset=3
                def __init__(self):super().__init__();self.app_dir=str(profile)
            class Home:
                task_repo=Repo()
                def flush_notes(self):pass
            host=Host();player=AthenaTaskStatusV4(Home(),host)
            try:
                player.show();host.show();app.processEvents()
                host.hide();app.processEvents()
                self.assertTrue(player.isVisible())
                self.assertIsNone(player.parentWidget())
                player.set_mode('dialog');app.processEvents()
                self.assertTrue(player._chat_input.isVisible())
                player.send_query('Покажи задачи на сегодня')
                self.assertFalse(player._busy)
                self.assertIn('На сегодня',player._dialog_messages.toPlainText())
                self.assertIn('Тестовая задача',player._dialog_messages.toPlainText())
                self.assertTrue((profile/'AthenaMiniV4'/'chat_history.json').is_file())
                self.assertEqual(player._mode,'dialog')
            finally:
                player.close();host.close()

if __name__=='__main__':unittest.main()
