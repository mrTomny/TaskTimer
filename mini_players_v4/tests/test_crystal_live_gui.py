import sys, unittest, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    QT=True
except ImportError:
    QT=False

@unittest.skipUnless(QT, 'PyQt6 runtime not installed here')
class CrystalGuiSmoke(unittest.TestCase):
    def test_window_creation_and_modes(self):
        from types import SimpleNamespace
        from mini_players_v4.crystal_live import CrystalLiveV4
        app = ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as temp:
            profile=Path(temp)/'TaskTimer_TestSandbox'; profile.mkdir()
            class FakeHost(QWidget):
                is_test_mode=True
                tz_offset=3
                def __init__(self):
                    super().__init__()
                    self.app_dir=str(profile)
            class FakeRepository:
                def get_all(self):
                    return [SimpleNamespace(id='one', task='Test', status='Ожидание',
                                            client='', time_spent=0, subtasks=[])]
            class FakeHome:
                def __init__(self):self.task_repo=FakeRepository()
                def get_current_task(self):return self.task_repo.get_all()[0]
            host=FakeHost();window=CrystalLiveV4(FakeHome(),host)
            try:
                self.assertIsNone(window.parentWidget())
                self.assertEqual((window.width(),window.height()),(205,228))
                window.show();app.processEvents()
                self.assertFalse(window.grab().isNull())
                window.toggle_mode();app.processEvents()
                self.assertEqual((window.width(),window.height()),(464,208))
            finally:
                window.close();host.close()

if __name__ == '__main__':unittest.main()
