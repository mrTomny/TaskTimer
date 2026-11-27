"""Task totals must fit the actual painted badge at compact sidebar widths."""
import unittest
from unittest.mock import patch


class TaskCounter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app=ensure_qt_test_application()

    def test_actual_badge_keeps_full_number_without_overlapping_add(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont,QFontMetrics
        from visual_prototype_v4 import panels
        from visual_prototype_v4.paintkit import font
        class CountOnly:
            def __init__(self,count):self.count=count
            def __len__(self):return self.count
            def __iter__(self):return iter(())
        sidebar=panels.TaskSidebar();sidebar.resize(240,300);sidebar.indices=[]
        try:
            for count in (0,9,99,122,999,1000,999999):
                with self.subTest(count=count):
                    sidebar.indices=CountOnly(count)
                    with patch.object(panels,'pill',wraps=panels.pill) as painted:
                        sidebar.grab()
                    badge=next(call.args for call in painted.call_args_list if call.args[5]==str(count))
                    _,x,y,width,height,text,*_=badge
                    visible=QFontMetrics(font(13,QFont.Weight.DemiBold)).elidedText(text,Qt.TextElideMode.ElideRight,width-10)
                    self.assertEqual(visible,text)
                    self.assertLess(x+width,sidebar.width()-48)
                    self.assertEqual(height,24)
        finally:sidebar.close();sidebar.deleteLater();self.app.processEvents()
