"""Windows GUI regression: clicking the painted capsule X really closes it."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
try:
    from PyQt6.QtCore import QPoint, Qt
    from PyQt6.QtWidgets import QWidget
    from PyQt6.QtTest import QTest
    from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
    from mini_players_v4.athena_live_status import AthenaTaskStatusV4
    QT=True
except ImportError:
    QT=False

@unittest.skipUnless(QT,'PyQt6 runtime unavailable')
class AthenaCloseGlyphQtSmoke(unittest.TestCase):
    def test_capsule_close_click_at_painted_cross_restores_main(self):
        if ROOT.name!='TaskTimer-4-DEV':self.skipTest('requires DEV root')
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as temp:
            profile=Path(temp)/'TaskTimer_TestSandbox';profile.mkdir()
            class Host(QWidget):
                is_test_mode=True
                tz_offset=3
                def __init__(self):
                    super().__init__();self.app_dir=str(profile);self.force_quit=False
            class Repo:
                def get_all(self):return []
            class Home:
                task_repo=Repo()
                def flush_notes(self):pass
            host=Host(); player=AthenaTaskStatusV4(Home(),host)
            try:
                player.set_mode('capsule')
                player.set_scale(.75)
                host.show(); player.show();app.processEvents()
                cross=QPoint(round(413*.75),round(22*.75))
                hit=player._mini_close_button
                self.assertTrue(hit.geometry().contains(cross),'Capsule X must fit transparent button')
                self.assertTrue(hit.isVisible())
                host.hide();player._mini_active_in_background=True
                app.processEvents()
                self.assertFalse(host.isVisible())
                # Click the transparent control at the exact painted cross.
                QTest.mouseClick(hit, Qt.MouseButton.LeftButton,
                                 pos=hit.mapFromParent(cross))
                app.processEvents()
                self.assertFalse(player.isVisible())
                self.assertTrue(host.isVisible())
            finally:
                player._mini_switch_in_progress=True
                player.close(); host.close()

    def test_cross_alignment_for_all_art_modes_and_scales(self):
        if ROOT.name!='TaskTimer-4-DEV':self.skipTest('requires DEV root')
        app=ensure_qt_test_application()
        with tempfile.TemporaryDirectory() as temp:
            profile=Path(temp)/'TaskTimer_TestSandbox';profile.mkdir()
            class Host(QWidget):
                is_test_mode=True;tz_offset=3
                def __init__(self):super().__init__();self.app_dir=str(profile)
            class Repo:
                def get_all(self):return []
            class Home:
                task_repo=Repo()
            host=Host();player=AthenaTaskStatusV4(Home(),host)
            try:
                player.show()
                for mode,x,y in [('capsule',413,22),('overview',425,29),('dialog',640,31)]:
                    player.set_mode(mode)
                    for scale in (.65,.75,.85,1.0):
                        player.set_scale(scale);app.processEvents()
                        point=QPoint(round(x*scale),round(y*scale))
                        with self.subTest(mode=mode,scale=scale):
                            self.assertTrue(player._mini_close_button.geometry().contains(point))
            finally:player.close();host.close()

if __name__=='__main__':unittest.main()
