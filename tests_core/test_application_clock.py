"""App clock, task projections and deadline scheduling share app-zone semantics."""
import json,os,sys,tempfile,unittest,logging
from contextlib import closing
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch,MagicMock


class ApplicationClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app=ensure_qt_test_application()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.close_logs)
        self.env=patch.dict(os.environ,{'APPDATA':self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
        self.argv=patch.object(sys,'argv',['checks','--test']);self.argv.start();self.addCleanup(self.argv.stop)
        self.instant=datetime(2026,11,15,21,30,42,tzinfo=timezone.utc)
        from tabs import time_service
        self.now=patch.object(time_service,'now',side_effect=lambda offset:self.instant.astimezone(time_service.get_timezone(offset)))
        self.now.start();self.addCleanup(self.now.stop)
    @staticmethod
    def close_logs():
        for handler in list(logging.getLogger('TaskTimer').handlers):
            handler.close();logging.getLogger('TaskTimer').removeHandler(handler)
    def test_clock_offset_day_rollover_and_task_countdown_agree(self):
        from unified_v4.application_clock import clock_reading
        from tabs.models import Task
        from visual_prototype_v4.live_adapter import view_task
        task=Task(deadline=datetime(2026,11,15,22,tzinfo=timezone.utc))
        for offset,date,time,day,deadline in ((4,'16 ноября 2026','01:30:42','ПОНЕДЕЛЬНИК','16.11.2026 02:00'),(-4,'15 ноября 2026','17:30:42','ВОСКРЕСЕНЬЕ','15.11.2026 18:00')):
            reading=clock_reading(offset);view=view_task(task,tz_offset=offset)
            self.assertEqual((reading.date,reading.time,reading.day),(date,time,day))
            self.assertEqual(view.deadline,deadline);self.assertEqual(view.state,'Ожидает')
            self.assertEqual(view.timer_display,'00:29:18')
            from mini_players_v4.crystal_live_model import display_for_task
            from unified_v4.calendar_live_model import project_calendar_tasks
            self.assertEqual(display_for_task(task,offset).next_at,deadline[-5:])
            entry=project_calendar_tasks([task],[],tz_offset=offset)[0]
            self.assertEqual(entry.time,deadline[-5:]);self.assertEqual(entry.day.strftime('%d.%m.%Y'),deadline[:10])
        self.assertEqual(task.deadline.utcoffset(),timedelta(0))
    def test_clock_uses_existing_tick_and_fits_titlebar_controls(self):
        from PyQt6.QtWidgets import QWidget
        from visual_prototype_v4.panels import TopBar
        from unified_v4.application_clock import ApplicationClock
        from tabs.events import events
        host=QWidget();host.tz_offset=4;bar=TopBar(host);clock=ApplicationClock(bar,host)
        bar.application_clock=clock;self.addCleanup(host.deleteLater)
        host.show()
        for width in (910,1090,1662):
            host.resize(width,52);bar.resize(width,52);bar.show();self.app.processEvents()
            self.assertGreater(clock.x(),width-481)  # Mini-player button ends here.
            self.assertLess(clock.geometry().right(),width-130)  # Native window controls.
            self.assertEqual(clock.height(),42)
        self.assertEqual(clock.reading.time,'01:30:42')
        host.tz_offset=-4;events.timer_tick.emit();self.assertEqual(clock.reading.time,'17:30:42')
        host.close()
    def test_task_editor_uses_app_date_at_midnight_and_converts_aware_deadline(self):
        from unified_v4.modals import V4TaskDialog
        from tabs.models import Task
        dialog=V4TaskDialog(tz_offset=4);self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.date_input.text(),'16.11.2026')
        self.assertEqual(dialog.time_input.currentText(),'02:30')
        self.instant=datetime(2026,11,15,19,30,tzinfo=timezone.utc)
        next_day=V4TaskDialog(tz_offset=4);self.addCleanup(next_day.deleteLater)
        self.assertEqual(next_day.date_input.text(),'16.11.2026')
        self.assertEqual(next_day.time_input.currentText(),'00:30')
        dialog.set_task_data(Task(deadline=datetime(2026,11,15,22,tzinfo=timezone.utc)))
        self.assertEqual(dialog.date_input.text(),'16.11.2026');self.assertEqual(dialog.time_input.currentText(),'02:00')
        dialog.close();next_day.close()
    def test_timezone_setting_updates_clock_and_task_view_immediately(self):
        from tests_core.test_working_settings import WorkingSettings
        case=WorkingSettings();case.app=self.app;case.setUp()
        try:
            from visual_prototype_v4.panels import TopBar
            from unified_v4.application_clock import ApplicationClock
            bar=TopBar(case.host);bar.application_clock=ApplicationClock(bar,case.host)
            ticks=[];home=NS(_tick=lambda:ticks.append(1),get_current_task=lambda:None)
            case.host._v4_crystal_workspace=NS(titlebar=bar,screens={'home':home})
            case.page._set_value('tz_offset',-4)
            self.assertEqual(bar.application_clock.reading.time,'17:30:42');self.assertEqual(ticks,[1])
            self.assertEqual(json.loads(Path(case.host.settings_file).read_text())['tz_offset'],-4)
        finally:case.tearDown();case.doCleanups()
    def test_unchanged_aware_deadline_edit_keeps_running_timer(self):
        from tabs.models import Task
        from tabs.database import DatabaseManager
        from tabs.repository import TaskRepository
        from tabs.controller import AppController
        db=DatabaseManager(Path(self.tmp.name)/'fixture.db');repo=TaskRepository(db)
        task=Task(deadline=datetime(2026,11,15,22,tzinfo=timezone.utc),status='В работе',time_spent=50)
        repo.add(task);control=AppController(repo,db,lambda:4);self.addCleanup(control.shutdown)
        self.assertTrue(control.handle_save_edit(task.id,{'task':'Changed name','date':'16.11.2026','time':'02:00'}))
        saved=repo.get_by_id(task.id)
        self.assertEqual(saved.status,'В работе');self.assertEqual(saved.deadline,task.deadline);self.assertEqual(saved.time_spent,50)
    def test_scheduler_does_not_expire_aware_deadline_early_in_another_zone(self):
        from unified_v4.host import V4Host,NotificationService
        from tabs.models import Task
        future=Task(deadline=self.instant+timedelta(minutes=30));past=Task(deadline=self.instant-timedelta(minutes=30))
        host=NS(tz_offset=4,task_repo=NS(get_all=lambda:[future,past],update=lambda task:None),
                db=MagicMock(),sound_type='system',sound_path='',show_timer_expired_toast=lambda task:None)
        with patch.object(NotificationService,'play_sound') as sound:
            V4Host.check_expired_tasks(host)
        self.assertEqual(future.status,'Ожидание');self.assertEqual(past.status,'Время вышло');self.assertEqual(sound.call_count,1)
