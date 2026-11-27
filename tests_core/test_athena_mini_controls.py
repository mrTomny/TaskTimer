import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch


class StatusProjection(unittest.TestCase):
    def test_status_precedence_and_stale_expiration(self):
        from tabs.models import Task
        from visual_prototype_v4.live_adapter import view_task
        instant=datetime(2026,11,15,12)
        for status,deadline,expected in [
            ('В работе',instant-timedelta(hours=2),'В работе'),
            ('Пауза',instant-timedelta(hours=2),'Пауза'),
            ('Ожидание',instant-timedelta(seconds=1),'Просрочено'),
            ('Ожидание',instant,'Просрочено'),
            ('Ожидание',instant+timedelta(seconds=1),'Ожидает'),
            ('Время вышло',instant+timedelta(hours=1),'Ожидает'),
            ('Завершено',instant-timedelta(days=1),'Готово')]:
            with self.subTest(status=status,deadline=deadline):
                task=Task(task='Test',status=status,deadline=deadline)
                self.assertEqual(view_task(task,now=instant).state,expected)
                self.assertEqual(task.status,status)


class MiniControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app=ensure_qt_test_application()
        cls.tmp=tempfile.TemporaryDirectory()
        cls.env=patch.dict(os.environ,{'APPDATA':cls.tmp.name});cls.env.start()
        cls.argv=patch.object(sys,'argv',['checks','--test']);cls.argv.start()

    @classmethod
    def tearDownClass(cls):
        import logging
        for h in list(logging.getLogger('TaskTimer').handlers):h.close();logging.getLogger('TaskTimer').removeHandler(h)
        cls.env.stop();cls.argv.stop();cls.tmp.cleanup()

    def setUp(self):
        from PyQt6.QtWidgets import QWidget
        from tabs.models import Task
        from tabs.database import DatabaseManager
        from tabs.repository import TaskRepository
        from tabs.controller import AppController
        from mini_players_v4.athena_live_status import AthenaTaskStatusV4
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        profile=Path(self.folder.name)/'TaskTimer_TestSandbox';profile.mkdir()
        self.host=QWidget();self.host.is_test_mode=True;self.host.app_dir=str(profile);self.host.tz_offset=4
        self.db=DatabaseManager(profile/'tasks_test.db');self.repo=TaskRepository(self.db)
        self.task=Task(task='Actual task',client='Test client',deadline=datetime.now()+timedelta(hours=2),
                       notes='Actual note',subtasks=[{'text':'Actual checklist','completed':False}])
        self.repo.add(self.task)
        self.host.controller=AppController(self.repo,self.db,lambda:4)
        self.home=NS(task_repo=self.repo,flush_notes=lambda:True)
        self.player=AthenaTaskStatusV4(self.home,self.host)
        self.player.show();self.host.hide();self.app.processEvents()

    def tearDown(self):
        self.host.controller.shutdown();self.player._mini_switch_in_progress=True
        self.player.close();self.host.close();self.player._poller.stop()
        self.player.deleteLater();self.host.deleteLater();self.app.processEvents()

    def test_all_sidebar_buttons_stay_inside_mini(self):
        for panel in ('chat','calendar','tasks','analytics','settings'):
            self.player.set_mode('dialog');self.player._live_buttons[panel].click();self.app.processEvents()
            self.assertEqual(self.player._panel,panel)
            self.assertFalse(self.host.isVisible())
            self.assertTrue(self.player._live_buttons[panel].isChecked())
        self.player._live_buttons['tasks'].click()
        self.assertIn('Actual task',self.player._dialog_messages.toPlainText())
        self.assertNotIn('main/',self.player._dialog_messages.toHtml())

    def test_task_details_and_transport_are_local(self):
        from PyQt6.QtCore import QUrl
        self.player.open_panel('tasks')
        self.player._panel_link(QUrl('athena:open/'+self.task.id))
        self.assertEqual(self.player._panel,'detail')
        self.assertIn('Actual note',self.player._dialog_messages.toPlainText())
        self.assertIn('Actual checklist',self.player._dialog_messages.toPlainText())
        self.player._panel_link(QUrl('athena:toggle/'+self.task.id))
        self.assertEqual(self.repo.get_by_id(self.task.id).status,'В работе')
        self.assertIn('В работе',self.player._dialog_messages.toPlainText())
        self.player._panel_link(QUrl('athena:toggle/'+self.task.id))
        self.assertEqual(self.repo.get_by_id(self.task.id).status,'Пауза')
        self.assertFalse(self.host.isVisible())

    def test_calendar_day_navigation(self):
        from PyQt6.QtCore import QUrl
        self.player.open_panel('calendar');day=self.player._panel_day
        self.player._panel_link(QUrl('athena:next'));self.assertEqual(self.player._panel_day,day+timedelta(days=1))
        self.player._panel_link(QUrl('athena:prev'));self.assertEqual(self.player._panel_day,day)

    def test_all_modes_and_scales_contain_visible_buttons(self):
        from mini_players_v4.athena_reference import MODES,SCALES,ART_SIZES,scaled_size
        for mode in MODES:
            for scale in SCALES:
                self.player.set_mode(mode);self.player.set_scale(scale);self.app.processEvents()
                self.assertEqual((self.player.width(),self.player.height()),scaled_size(ART_SIZES[mode],scale))
                for key,button in self.player._live_buttons.items():
                    if not button.isHidden():
                        self.assertTrue(self.player.rect().contains(button.geometry()),(mode,scale,key))
        self.player.set_mode('dialog');self.player._live_buttons['compact'].click()
        self.assertEqual(self.player._mode,'capsule')
        self.player._live_buttons['capsule_chat'].click();self.assertEqual(self.player._mode,'dialog')
        self.player._live_buttons['pin'].click();self.assertTrue(self.player._pinned)
