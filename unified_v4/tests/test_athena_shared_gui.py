"""Windows Qt smoke for the new shared Athena / mini-player TEST flow."""
from pathlib import Path
from types import SimpleNamespace as NS
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from unified_v4.athena_shared_conversation import AthenaSharedConversation
    from visual_athena_v4.window import AthenaV4Window
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    from tabs.time_service import now
    QT = True
except ImportError:
    QT = False


@unittest.skipUnless(QT, 'PyQt6 runtime unavailable')
class SharedAthenaGuiSmoke(unittest.TestCase):
    def test_main_and_mini_show_the_same_real_history(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('needs isolated DEV tree')
        app = ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / 'TaskTimer_TestSandbox'
            profile.mkdir()
            class Repo:
                def get_all(self):
                    return [NS(task='Тестовая задача 1С', status='Ожидание',
                               deadline=now(3), agreed_deadline=None)]
            class Host(QWidget):
                is_test_mode = True
                tz_offset = 3
                def __init__(self):
                    super().__init__()
                    self.app_dir = str(profile)
            class Home:
                task_repo = Repo()
                def flush_notes(self): pass
            host = Host()
            bridge = AthenaSharedConversation(host, Home.task_repo)
            host._v4_athena_shared_conversation = bridge
            page = AthenaV4Window('compact')
            mini = None
            try:
                page.attach_live_conversation(bridge)
                page._set_prompt('Покажи задачи на сегодня')
                page._send()
                app.processEvents()
                self.assertIn('Тестовая задача 1С',
                              page.session.current.messages[-1].text)
                mini = AthenaTaskStatusV4(Home(), host)
                mini.set_mode('dialog')
                self.assertIn('Тестовая задача 1С', mini._dialog_messages.toPlainText())
                mini.send_query('Покажи задачи на сегодня')
                app.processEvents()
                self.assertEqual(len(page.session.current.messages), 4)
                self.assertEqual(len(bridge.store.read()), 4)
                self.assertEqual(bridge.store.read()[-1]['role'], 'athena')
                self.assertFalse(bridge.busy)
            finally:
                if mini is not None:
                    mini._mini_switch_in_progress = True
                    mini.close()
                page.close()
                host.close()


if __name__ == '__main__':
    unittest.main()
