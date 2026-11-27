"""Native PyQt6 readability and history access smoke test."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    QT = True
except ImportError:
    QT = False


@unittest.skipUnless(QT, 'PyQt6 runtime unavailable')
class AthenaReadabilityGui(unittest.TestCase):
    def test_history_and_text_at_75_percent(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('requires installed DEV root')
        app = ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / 'TaskTimer_TestSandbox'
            profile.mkdir()
            class Repo:
                def get_all(self):
                    return [SimpleNamespace(task='Демонстрация', status='В работе',
                        deadline=None, agreed_deadline=None, subtasks=[],
                        time_spent=0, active_since=None)]
            class Home:
                task_repo = Repo()
                def flush_notes(self):
                    pass
            class Host(QWidget):
                is_test_mode = True
                tz_offset = 3
                def __init__(self):
                    super().__init__()
                    self.app_dir = str(profile)
            host = Host()
            window = AthenaTaskStatusV4(Home(), host)
            try:
                window.show()
                window.set_mode('dialog')
                app.processEvents()
                self.assertEqual(window._scale, .75)
                self.assertTrue(window._chat_input.isVisible())
                self.assertEqual(window._dialog_messages.font().pixelSize(), 14)
                window.send_query('Покажи задачи на сегодня')
                self.assertIn('На сегодня', window._dialog_messages.toPlainText())
                self.assertTrue((profile / 'AthenaMiniV4' / 'chat_history.json').is_file())
                window.set_chat_font_px(16)
                self.assertEqual(window._dialog_messages.font().pixelSize(), 16)
                window.set_mode('capsule')
                window.open_history()
                self.assertEqual(window._mode, 'dialog')
                self.assertIn('Покажи задачи на сегодня', window._dialog_messages.toPlainText())
                # Readable history remains after constructing the window again.
                window.close()
                another = AthenaTaskStatusV4(Home(), host)
                try:
                    another.show()
                    another.open_history()
                    app.processEvents()
                    self.assertIn('Покажи задачи на сегодня', another._dialog_messages.toPlainText())
                finally:
                    another.close()
            finally:
                window.close()
                host.close()


if __name__ == '__main__':
    unittest.main()
