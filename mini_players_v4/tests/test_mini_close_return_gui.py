"""Real Qt smoke: close X restores hidden host; style switch must not."""
import sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
try:
    from PyQt6.QtWidgets import QWidget
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    from mini_players_v4.crystal_live import CrystalLiveV4
    QT=True
except ImportError:
    QT=False

@unittest.skipUnless(QT,'PyQt6 runtime unavailable')
class MiniPlayerCloseGuiTests(unittest.TestCase):
    def test_close_click_restores_main_for_both_skins(self):
        if ROOT.name != 'TaskTimer-4-DEV':self.skipTest('DEV install required')
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as d:
            profile=Path(d)/'TaskTimer_TestSandbox';profile.mkdir()
            class Host(QWidget):
                is_test_mode=True
                tz_offset=3
                def __init__(self):super().__init__();self.app_dir=str(profile);self.force_quit=False
            class Repo:
                def get_all(self):return []
            class Home:
                task_repo=Repo()
                def flush_notes(self): pass
                def get_current_task(self):return None
            host=Host()
            try:
                for kind in ('crystal','athena'):
                    player=CrystalLiveV4(Home(),host) if kind=='crystal' else AthenaTaskStatusV4(Home(),host)
                    try:
                        host.show();player.show();app.processEvents()
                        host.hide();player._mini_active_in_background=True;app.processEvents()
                        self.assertFalse(host.isVisible())
                        self.assertTrue(player._mini_close_button.isVisible())
                        player._mini_close_button.click();app.processEvents()
                        self.assertTrue(host.isVisible(),kind)
                        self.assertFalse(player.isVisible())
                    finally:
                        player._mini_switch_in_progress=True
                        player.close();player._mini_switch_in_progress=False
            finally:host.close()

    def test_switch_no_restore_and_orb_has_cross(self):
        if ROOT.name != 'TaskTimer-4-DEV':self.skipTest('DEV install required')
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as d:
            profile=Path(d)/'TaskTimer_TestSandbox';profile.mkdir()
            class Host(QWidget):
                is_test_mode=True; tz_offset=3
                def __init__(self):super().__init__();self.app_dir=str(profile);self.force_quit=False
            class Repo:
                def get_all(self):return []
            class Home:
                task_repo=Repo()
                def flush_notes(self):pass
            host=Host();p=AthenaTaskStatusV4(Home(),host)
            try:
                host.show();p.show();p.set_mode('orb');app.processEvents()
                self.assertEqual(p._mini_close_button.text(),'×')
                host.hide();p._mini_active_in_background=True
                p._mini_switch_in_progress=True
                p.close();p._mini_switch_in_progress=False
                app.processEvents()
                self.assertFalse(host.isVisible())
            finally:p.close();host.close()

if __name__=='__main__':unittest.main()
