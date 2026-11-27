"""Real Qt signal/controller checks; only a temporary TEST profile is used."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from tabs.database import DatabaseManager
from tabs.repository import TaskRepository
from tabs.models import Task

_APP = None


@unittest.skipUnless(importlib.util.find_spec('PyQt6'), 'PyQt6 is required')
class ControllerRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global _APP
        cls.folder = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {'APPDATA': cls.folder.name})
        cls.argv = patch.object(sys, 'argv', ['test', '--test'])
        cls.env.start(); cls.argv.start()
        from PyQt6.QtWidgets import QApplication
        _APP = QApplication.instance() or QApplication([])
        from tabs.controller import AppController
        cls.Controller = AppController

    @classmethod
    def tearDownClass(cls):
        # Do not leave a Windows log handle on the synthetic profile.
        import logging
        logger = logging.getLogger('TaskTimer')
        for h in list(logger.handlers):
            h.close(); logger.removeHandler(h)
        cls.argv.stop(); cls.env.stop(); cls.folder.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = DatabaseManager(Path(self.temp.name)/'tasks.db')
        self.repo = TaskRepository(self.db)
        self.control = self.Controller(self.repo,self.db,lambda:3)
        self.addCleanup(self.control.shutdown)
        self.errors=[]
        self.control.operation_failed.connect(self.errors.append)

    def create(self, text='Задача', start=False):
        key=self.control.handle_add_task(dict(task=text,date='13.11.2026',time='19:00',start_immediately=start))
        self.assertTrue(key)
        return self.repo.get_by_id(key)

    def test_quick_start_is_one_undo_and_restart_restores_controller(self):
        t=self.create(start=True)
        self.assertEqual(t.status,'В работе')
        self.assertEqual(self.control.active_task_id,t.id)
        self.assertTrue(self.control.handle_undo())
        self.assertEqual(self.repo.get_all(),[])
        self.assertFalse(self.control.has_active_task())
        self.assertTrue(self.control.handle_redo())
        self.assertEqual(self.control.active_task_id,t.id)
        self.control.shutdown()
        repo=TaskRepository(DatabaseManager(self.db.db_file))
        restart=self.Controller(repo,repo.db,lambda:3)
        self.addCleanup(restart.shutdown)
        self.assertEqual(restart.active_task_id,t.id)

    def test_switch_pauses_old_task_in_same_transaction(self):
        first=self.create('Первая',True); second=self.create('Вторая')
        self.control.handle_start_work(second)
        self.assertFalse(self.repo.get_by_id(first.id).active_since)
        self.assertTrue(self.repo.get_by_id(second.id).active_since)
        self.control.handle_undo()
        self.assertTrue(self.repo.get_by_id(first.id).active_since)
        self.assertFalse(self.repo.get_by_id(second.id).active_since)
        self.assertEqual(self.control.active_task_id,first.id)
        # Chained undo after timer resumption must remain possible.
        self.assertTrue(self.control.handle_undo())
        self.assertEqual(len(self.repo.get_all()),1)

    def test_idempotent_start_and_zero_false_success_on_commit_failure(self):
        t=self.create(start=True)
        before=self.db.task_row(t.id)
        self.control.handle_start_work(t)
        self.assertEqual(self.db.task_row(t.id),before)
        import sqlite3
        with patch.object(self.db,'upsert_task',side_effect=sqlite3.OperationalError('disk full')):
            self.assertFalse(self.control.handle_update_task_notes(t.id,'не сохранено'))
        self.assertTrue(self.errors)
        self.assertEqual(self.repo.get_by_id(t.id).notes,'')

    def test_delete_running_task_undo_resumes_from_boundary(self):
        t=self.create(start=True)
        t=self.repo.get_by_id(t.id)
        t.active_since=(datetime.now()-timedelta(seconds=10)).strftime('%Y-%m-%d %H:%M:%S')
        self.repo.update(t)
        self.control.handle_delete_task(t)
        deleted=self.repo.get_by_id(t.id)
        self.assertFalse(deleted.active_since)
        spent=deleted.time_spent
        self.assertGreaterEqual(spent,10)
        self.control.handle_undo()
        restored=self.repo.get_by_id(t.id)
        self.assertFalse(restored.deleted)
        self.assertTrue(restored.active_since)
        self.assertGreaterEqual(restored.time_spent,10)
        self.assertLess(abs((datetime.now()-datetime.fromisoformat(restored.active_since)).total_seconds()),2)
        self.assertTrue(self.control.handle_redo())
        self.assertTrue(self.repo.get_by_id(t.id).deleted)

    def test_task_notes_failed_save_remains_dirty_in_real_editor(self):
        from PyQt6.QtWidgets import QWidget
        from visual_prototype_v4.live_integration import LiveWorkspaceV4
        t=self.create()
        host=QWidget();host.tz_offset=3
        view=LiveWorkspaceV4(self.repo,self.control,host)
        view.notes.text.setPlainText('Текст, который нельзя потерять')
        with patch.object(self.db,'upsert_task',side_effect=OSError('disk full')):
            self.assertFalse(view.flush_notes())
        self.assertTrue(view._dirty)
        self.assertIn('нельзя потерять',view.notes.text.toPlainText())
        self.assertTrue(view.flush_notes())
        self.assertFalse(view._dirty)
        view.close();host.close()
        view.deleteLater();host.deleteLater()
        _APP.processEvents()

    def test_pause_resume_and_undo_keep_one_frozen_elapsed_value(self):
        from tabs.time_service import get_timer_state
        t=self.create(start=True)
        self.assertTrue(self.control.handle_pause_task(t))
        paused=self.repo.get_by_id(t.id)
        self.assertEqual(paused.status,'Пауза')
        self.assertFalse(paused.active_since)
        self.assertEqual(get_timer_state(paused,3).mode,'paused')
        self.assertFalse(self.control.has_active_task())
        self.assertTrue(self.control.handle_start_work(paused))
        self.assertTrue(self.control.handle_undo())
        self.assertEqual(self.repo.get_by_id(t.id).status,'Пауза')
        self.assertTrue(self.control.handle_redo())
        self.assertEqual(self.control.active_task_id,t.id)

    def test_stale_open_edit_dialog_is_refused(self):
        t=self.create()
        old=t.updated_at.isoformat()
        self.control.handle_update_task_notes(t.id,'Новое изменение')
        self.assertFalse(self.control.handle_save_edit(t.id,{'task':'Старое имя','_expected_updated_at':old}))
        self.assertEqual(self.repo.get_by_id(t.id).task,'Задача')
        self.assertTrue(self.errors)

    def test_failed_switch_keeps_sql_cache_and_monotonic_clock_together(self):
        from tabs import time_service as clock
        import sqlite3
        first=self.create('First',True);second=self.create('Second')
        tick=[100.0]
        key=(first.id,first.active_since)
        with patch.dict(clock._session_anchors,{key:(100.0,30)},clear=True), patch.object(clock,'_elapsed_clock',side_effect=lambda:tick[0]):
            original=self.db.upsert_task
            def fail_second(task,**kw):
                if task.id==second.id:raise sqlite3.OperationalError('injected second-row failure')
                return original(task,**kw)
            with patch.object(self.db,'upsert_task',side_effect=fail_second):
                self.assertFalse(self.control.handle_start_work(second))
            tick[0]=104.0
            self.assertEqual(clock.active_session_seconds(first),34)
            self.assertEqual(self.repo.get_by_id(first.id).status,'В работе')
            self.assertEqual(self.repo.get_by_id(second.id).status,'Ожидание')
            self.assertEqual(self.control.active_task_id,first.id)
            self.assertTrue(self.errors)

    def test_settings_write_failure_preserves_bytes_and_unknown_fields(self):
        from tabs.services import SettingsService
        path=Path(self.temp.name)/'settings.json'
        path.write_text(json.dumps({'v4_mini_player_kind':'athena','beta_channel':None,'future':{'x':1}}))
        service=SettingsService(path)
        self.assertIs(service.load()['beta_channel'],False)
        service.save({'volume_level':40})
        self.assertEqual(service.load()['future'],{'x':1})
        before=path.read_bytes()
        with patch('tabs.services.os.replace',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):service.save({'volume_level':50})
        self.assertEqual(path.read_bytes(),before)


if __name__=='__main__':unittest.main()


class EmptyDeadlineDialog(unittest.TestCase):
    def test_reschedule_undated_task_can_open_and_cancel_without_mutation(self):
        from types import SimpleNamespace
        from unified_v4.modal_host import UnifiedModalHostMixin
        from PyQt6.QtWidgets import QDialog
        from unittest.mock import Mock,patch
        host=SimpleNamespace(tz_offset=3)
        task=Task(deadline=None,agreed_deadline=None)
        dialog=Mock();dialog.exec.return_value=QDialog.DialogCode.Rejected
        with patch('unified_v4.secondary_ui.V4RescheduleDialog',return_value=dialog) as factory, patch('tabs.utils.NotificationService.stop_sound'):
            UnifiedModalHostMixin.reschedule_task(host,task)
        args=factory.call_args.args
        self.assertEqual(args[0],host)
        self.assertRegex(args[1],r'^\d{2}\.\d{2}\.\d{4}$')
        self.assertRegex(args[2],r'^\d{2}:\d{2}$')
        self.assertIsNone(task.deadline)
