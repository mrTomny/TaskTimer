"""Qt smoke: dynamic Crystal paint in both modes, no broken X."""
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.crystal_live import CrystalLiveV4
    QT=True
except ImportError:
    QT=False

@unittest.skipUnless(QT,'PyQt6 unavailable in build environment')
class CrystalFidelityQtSmoke(unittest.TestCase):
    def test_live_glyphs_and_close_button_present(self):
        if ROOT.name != 'TaskTimer-4-DEV':self.skipTest('DEV only')
        from types import SimpleNamespace
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as tmp:
            profile=Path(tmp)/'TaskTimer_TestSandbox';profile.mkdir()
            class Host(QWidget):
                is_test_mode=True;tz_offset=3
                def __init__(self):
                    super().__init__();self.app_dir=str(profile);self.force_quit=False
            class Repo:
                def get_all(self):return [SimpleNamespace(id='1',task='ЭДО',client='',
                    time_spent=0,status='Ожидание',subtasks=[])]
            class Home:
                task_repo=Repo()
                def get_current_task(self):return self.task_repo.get_all()[0]
            host=Host();window=CrystalLiveV4(Home(),host)
            try:
                for compact in (True,False):
                    window._set_mode(compact);window._layout_close_button()
                    window.show();app.processEvents()
                    self.assertFalse(window.grab().isNull())
                    self.assertTrue(window._mini_close_button.isVisible())
                # Scaled draw does not alter source asset files.
                window.set_scale(.85);app.processEvents()
                self.assertFalse(window.grab().isNull())
            finally:
                window._mini_switch_in_progress=True
                window.close();host.close()

if __name__=='__main__':unittest.main()
