import json
import sqlite3
import unittest
from contextlib import closing
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch,Mock

import tests_core.test_working_settings as fixtures


class AthenaReminders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.WorkingSettings.setUpClass();cls.app=fixtures.WorkingSettings.app

    def setUp(self):
        self.fixture=fixtures.WorkingSettings();self.fixture.app=self.app;self.fixture.setUp()
        from unified_v4.athena_reminders import ReminderEngine
        from tabs.models import Task
        self.Task=Task;self.host=self.fixture.host;self.host.tz_offset=4
        self.db=self.fixture.db;self.engine=ReminderEngine(self.db)
        self.current=datetime(2026,11,15,12,0,tzinfo=timezone(timedelta(hours=4)))
        self.values={'athena_reminders_enabled':True,'athena_reminder_quiet_enabled':True,
                     'athena_reminder_lead_minutes':30,'athena_reminder_quiet_start':22,'athena_reminder_quiet_end':8}

    def tearDown(self):
        delivery=getattr(self.host,'_v4_reminders',None)
        if delivery is not None:delivery.shutdown()
        if hasattr(self,'bridge'):self.bridge.shutdown();self.host.controller.shutdown()
        self.fixture.tearDown();self.fixture.doCleanups()

    def task(self,minutes=20,**kwargs):
        item=self.Task(task='Проверить документы',client='Клиент',deadline=self.current+timedelta(minutes=minutes),**kwargs)
        self.db.upsert_task(item);return item

    def scan(self,current=None):return self.engine.scan(current or self.current,4,self.values)

    def test_proactive_without_request_and_no_task_or_journal_mutation(self):
        task=self.task();before=self.db.task_row(task.id)
        rows=self.scan();self.assertEqual(len(rows),1);self.assertEqual(rows[0]['kind'],'soon')
        self.assertEqual(self.db.task_row(task.id),before)
        self.engine.notified(rows,self.current)
        self.assertEqual(self.scan(self.current+timedelta(minutes=11)),[])
        self.assertEqual(len(self.engine.rows()),1)

    def test_default_five_minutes_and_punctual_deadline_escalation(self):
        values={**self.values};values.pop('athena_reminder_lead_minutes')
        self.task(6)
        self.assertEqual(self.engine.scan(self.current,4,values),[])
        warning_time=self.current+timedelta(minutes=1)
        rows=self.engine.scan(warning_time,4,values)
        self.assertEqual([r['kind'] for r in rows],['soon'])
        self.engine.notified(rows,warning_time)
        another=self.task(8)
        rows=self.engine.scan(self.current+timedelta(minutes=3),4,values)
        self.assertEqual([r['task_id'] for r in rows],[another.id])
        rows=self.engine.scan(self.current+timedelta(minutes=6),4,values)
        self.assertTrue(any(r['kind']=='overdue' for r in rows))

    def test_reduced_lead_defers_already_queued_advance_warning(self):
        self.task(20);self.values['athena_reminder_quiet_start']=12
        self.values['athena_reminder_quiet_end']=13
        self.assertEqual(self.scan(),[])
        self.assertEqual(len(self.engine.rows()),1)
        self.values['athena_reminder_quiet_enabled']=False
        self.values['athena_reminder_lead_minutes']=5
        self.assertEqual(self.scan(),[])
        self.assertEqual(len(self.scan(self.current+timedelta(minutes=15))),1)

    def test_once_soon_and_once_overdue_survive_restart(self):
        self.task();rows=self.scan();self.engine.notified(rows,self.current)
        from unified_v4.athena_reminders import ReminderEngine
        self.engine=ReminderEngine(self.db)
        self.assertEqual(self.scan(self.current+timedelta(minutes=15)),[])
        rows=self.scan(self.current+timedelta(minutes=21));self.assertEqual([r['kind'] for r in rows],['overdue'])
        self.engine.notified(rows,self.current+timedelta(minutes=21))
        self.assertEqual(self.scan(self.current+timedelta(days=2)),[])

    def test_snooze_crossing_deadline_defers_overdue(self):
        self.task(5);rows=self.scan();self.engine.notified(rows,self.current)
        self.engine.act([rows[0]['id']],'snooze',self.current)
        self.assertEqual(self.scan(self.current+timedelta(minutes=12)),[])
        outstanding=self.engine.outstanding(4,self.current+timedelta(minutes=12))
        self.assertTrue(any(r['kind']=='soon' for r in outstanding))
        rows=self.scan(self.current+timedelta(minutes=15))
        self.assertEqual([r['kind'] for r in rows],['overdue'])

    def test_quiet_hours_cross_midnight_catchup_and_disabled(self):
        self.task(-60)
        evening=self.current.replace(hour=23)
        self.assertEqual(self.scan(evening),[])
        self.assertEqual(self.scan(evening+timedelta(hours=8)),[])
        rows=self.scan(evening+timedelta(hours=9));self.assertEqual(len(rows),1)
        self.values['athena_reminders_enabled']=False;self.assertEqual(self.scan(),[])
        self.values['athena_reminders_enabled']=True
        self.values['athena_reminder_quiet_start']=8;self.values['athena_reminder_quiet_end']=8
        self.assertEqual(self.scan(),[])

    def test_completed_deleted_rescheduled_excluded_and_new_deadline_rearmed(self):
        task=self.task();rows=self.scan();self.engine.notified(rows,self.current)
        task.deadline+=timedelta(minutes=1);self.db.upsert_task(task)
        rows=self.scan(self.current+timedelta(minutes=11));self.assertEqual(len(rows),1)
        self.assertNotEqual(rows[0]['deadline'],self.engine.rows()[0]['deadline'])
        task.status='Завершено';self.db.upsert_task(task);self.assertEqual(self.scan(self.current+timedelta(minutes=12)),[])
        task.status='Ожидание';task.deleted=True;self.db.upsert_task(task)
        self.assertEqual(self.engine.outstanding(4,self.current),[])

    def test_batches_cooldown_manual_punctual_and_acknowledge(self):
        tasks=[self.task(i) for i in range(-8,0)]
        rows=self.scan();self.assertEqual(len(rows),5);self.engine.notified(rows,self.current)
        self.assertEqual(self.scan(self.current+timedelta(minutes=1)),[])
        self.assertEqual(len(self.scan(self.current+timedelta(minutes=10))),3)
        key=self.engine.manual(tasks[0].id,self.current+timedelta(minutes=1))
        rows=self.scan(self.current+timedelta(minutes=1));self.assertEqual([r['id'] for r in rows],[key])
        self.engine.act([key],'dismiss',self.current);self.assertNotIn(key,[r['id'] for r in self.engine.outstanding(4,self.current)])
        self.assertEqual(self.db.load_tasks()[0].status,'Ожидание')

    def test_offset_and_legacy_naive_deadline(self):
        task=self.task();task.deadline=task.deadline.astimezone(timezone.utc);self.db.upsert_task(task)
        rows=self.scan();self.assertEqual(len(rows),1)
        self.assertIn('15.11.2026 12:20',self.engine.describe(rows,4))
        task.deadline=task.deadline.astimezone(timezone(timedelta(hours=4))).replace(tzinfo=None)
        self.db.upsert_task(task);self.assertEqual(self.scan()[0]['id'],rows[0]['id'])

    def test_additive_schema_preflight_and_corruption_rejection(self):
        from unified_v4.stability_preflight import _check_sqlite,TestProfileIntegrityError
        task=self.task();self.scan();_check_sqlite(Path(self.db.db_file))
        with closing(self.db.journal.connect()) as conn,conn:
            conn.execute("UPDATE v4_athena_reminders SET due_at='broken'")
        with self.assertRaises(TestProfileIntegrityError):_check_sqlite(Path(self.db.db_file))
        self.assertEqual(self.db.task_row(task.id)['task'],task.task)

    def setup_delivery(self):
        from tabs.controller import AppController
        from tabs.repository import TaskRepository
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        from unified_v4.athena_reminders_ui import AthenaReminderDelivery
        repo=TaskRepository(self.db);self.host.controller=AppController(repo,self.db,lambda:4)
        self.bridge=AthenaSharedConversation(self.host,repo)
        self.host._v4_athena_shared_conversation=self.bridge
        self.host._v4_reminders=AthenaReminderDelivery(self.host)
        return self.host._v4_reminders

    def test_delivery_chat_popup_actions_and_failed_history_retry(self):
        from tabs.utils import NotificationService
        delivery=self.setup_delivery();task=self.task();rows=self.scan()
        self.host.tray_icon=Mock()
        with patch.object(self.bridge,'_append',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):delivery.deliver(rows,self.current)
        self.assertEqual(self.engine.rows()[0]['state'],'pending');self.assertIsNone(delivery.popup)
        with patch.object(NotificationService,'play_sound') as sound:
            delivery.deliver(rows,self.current);self.app.processEvents()
            self.assertEqual(len(self.bridge.store.read()),1);self.assertTrue(delivery.popup.isVisible())
            sound.assert_called_once();self.assertIs(sound.call_args.kwargs['loop'],False)
        self.host.tray_icon.showMessage.assert_not_called()
        with patch('unified_v4.athena_reminders.now',return_value=self.current):
            self.assertTrue(any('Позже 15 мин' in x for x in self.bridge.action_hint()[1]))
        delivery.act([rows[0]['id']],'snooze');self.assertIsNone(delivery.popup)
        self.assertEqual(self.db.task_row(task.id)['status'],'Ожидание')

    def test_manual_chat_creation_management_and_task_unchanged(self):
        delivery=self.setup_delivery();task=self.task();before=self.db.task_row(task.id)
        self.bridge.context_provider=lambda:task
        with patch('unified_v4.athena_reminders.now',return_value=self.current):
            self.assertTrue(self.bridge.submit('Напомни о выбранной задаче через 30 минут'))
            row=self.engine.rows()[0];self.assertEqual(row['kind'],'manual')
            self.assertEqual(datetime.fromisoformat(row['due_at']),self.current+timedelta(minutes=30))
            for command in ('Напоминания Хроны', 'Напоминания Эйры', 'Напоминания Афины'):
                with self.subTest(command=command):
                    self.assertTrue(self.bridge.submit(command))
                    self.assertIn('Следующий сигнал',self.bridge.store.read()[-1]['text'])
                    self.assertFalse(self.bridge.busy)
                    self.assertEqual(self.engine.rows(), [row])
            self.bridge.submit('Принято · '+row['id'][:8]);self.assertEqual(self.engine.rows()[0]['state'],'dismissed')
            self.bridge.submit('Принято · '+row['id'][:8]);self.assertIn('устарела',self.bridge.store.read()[-1]['text'])
        self.assertEqual(self.db.task_row(task.id),before)

    def test_optional_voice_falls_back_and_zero_volume_stays_silent(self):
        from tabs.utils import NotificationService
        delivery=self.setup_delivery();self.task();rows=self.scan()
        self.host.sound_type='athena_voice';self.host.volume_level=50
        with patch.object(NotificationService,'play_sound') as sound:
            delivery.deliver(rows,self.current)
            self.assertEqual(sound.call_args.args[0],'system')
        self.host.volume_level=0
        with patch.object(NotificationService,'play_sound') as sound:
            delivery.deliver(rows,self.current)
            sound.assert_not_called()

    def test_manual_exact_date_and_errors_do_not_start_model(self):
        self.setup_delivery();task=self.task();self.bridge.context_provider=lambda:task
        with patch('unified_v4.athena_reminders.now',return_value=self.current),patch('unified_v4.athena_commands.now',return_value=self.current):
            self.bridge.submit('Напомни о выбранной задаче завтра в 15:00')
            self.assertEqual(len(self.engine.rows()),1)
            for text in ('через 0 минут','в пятницу','31.02.2026 в 10:00'):
                self.bridge.submit('Напомни о выбранной задаче '+text)
            self.assertEqual(len(self.engine.rows()),1);self.assertFalse(self.bridge.busy)

    def test_real_setting_validation_persistence_and_search(self):
        from unified_v4.settings_live_access import save_test_setting
        for key,value in (('athena_reminders_enabled',False),('athena_reminder_lead_minutes',15),
                          ('athena_reminder_quiet_start',23),('athena_reminder_quiet_end',7)):
            save_test_setting(self.host,key,value)
            self.assertEqual(json.loads(Path(self.host.settings_file).read_text())[key],value)
        for key,value in (('athena_reminder_lead_minutes',True),('athena_reminder_quiet_end',24)):
            with self.assertRaises(ValueError):save_test_setting(self.host,key,value)
        self.fixture.page.search.setText('напоминания');self.assertEqual(self.fixture.page.category,'notifications')

    def test_legacy_status_transition_remains_without_duplicate_alerts(self):
        from unified_v4.host import V4Host
        from tabs.repository import TaskRepository
        from tabs.utils import NotificationService
        self.setup_delivery();task=self.task(-1)
        self.host.task_repo=TaskRepository(self.db);self.host.db=self.db
        self.host.show_timer_expired_toast=Mock();self.host.tray_icon=Mock()
        with patch('tabs.time_service.now',return_value=self.current),patch.object(NotificationService,'play_sound') as sound:
            V4Host.check_expired_tasks(self.host)
        self.assertEqual(self.db.task_row(task.id)['status'],'Время вышло')
        sound.assert_not_called();self.host.show_timer_expired_toast.assert_not_called()
        self.host.tray_icon.showMessage.assert_not_called()

    def test_reminder_state_in_verified_full_backup(self):
        from unified_v4 import full_backup
        task=self.task();rows=self.scan();self.engine.notified(rows,self.current)
        self.engine.act([rows[0]['id']],'snooze',self.current)
        name=full_backup.create(self.host)
        snapshot=Path(self.host.app_dir)/'FullBackups'/name
        full_backup.validate(snapshot)
        with closing(sqlite3.connect(snapshot/'tasks_test.db')) as conn:
            row=conn.execute('SELECT id,state,due_at FROM v4_athena_reminders').fetchone()
        self.assertEqual(row[0],rows[0]['id']);self.assertEqual(row[1],'pending')
        self.assertEqual(datetime.fromisoformat(row[2]),self.current+timedelta(minutes=15))

    def test_notification_rows_and_labels_fit_minimum_settings_size(self):
        from PyQt6.QtTest import QTest
        from unified_v4.settings_live_integration import LiveChoiceRow
        from unified_v4.combo_popup_guard import install_combo_popup_guard
        install_combo_popup_guard(self.app)
        page=self.fixture.page
        page.resize(920,640);page._select_category('notifications');QTest.qWait(30)
        sheet=page.scroll_col.itemAt(0).widget()
        rows=[sheet.layout().itemAt(i).widget() for i in range(sheet.layout().count())]
        rows=[r for r in rows if r is not None]
        for previous,current in zip(rows,rows[1:]):
            self.assertLess(previous.geometry().bottom(),current.geometry().top())
        for row in page.findChildren(LiveChoiceRow):
            if 'тихих часов' in row.selector.accessibleName():
                row.selector.showPopup();QTest.qWait(20)
                popup=row.selector.view().window()
                self.assertTrue(page.frameGeometry().contains(popup.frameGeometry()))
                row.selector.hidePopup()
