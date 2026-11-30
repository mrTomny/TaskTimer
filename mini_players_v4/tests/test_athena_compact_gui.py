"""Native offscreen smoke: no bleed, no broken mode changes; TEST-only."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    QT = True
except ImportError:
    QT = False


@unittest.skipUnless(QT, 'PyQt6 runtime unavailable')
class AthenaCompactGui(unittest.TestCase):
    def test_capsule_overview_at_all_scales_and_readable_dialog(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('DEV root is required')
        app = ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / 'TaskTimer_TestSandbox'
            profile.mkdir()
            class Repo:
                def get_all(self):
                    return [SimpleNamespace(task='ЭДО: задачи с очень длинным названием',
                        status='В работе',deadline=None,agreed_deadline=None,
                        subtasks=[],time_spent=500,active_since=None,id='demo')]
            class Home:
                task_repo=Repo()
                def flush_notes(self): pass
            class Host(QWidget):
                is_test_mode=True
                tz_offset=3
                def __init__(self):
                    super().__init__();self.app_dir=str(profile)
            host=Host()
            win=AthenaTaskStatusV4(Home(),host)
            try:
                win.show()
                for mode in ('capsule','overview'):
                    win.set_mode(mode)
                    for scale in (.65,.75,.85,1.0):
                        win.set_scale(scale)
                        app.processEvents()
                        image=win.grab().toImage()
                        self.assertFalse(image.isNull())
                        self.assertEqual(image.width(),win.width())
                        self.assertEqual(image.height(),win.height())
                win.set_mode('dialog')
                app.processEvents()
                self.assertEqual(win._dialog_messages.font().pixelSize(),14)
                self.assertTrue(win._chat_input.isVisible())
            finally:
                win.close()
                host.close()


if __name__=='__main__':
    unittest.main()
