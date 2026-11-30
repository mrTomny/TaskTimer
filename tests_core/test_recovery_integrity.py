"""Recovered-state regressions: real SQLite/cache, clocks and read-only startup."""
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from tabs.database import DatabaseManager
from tabs.models import Task
from tabs.repository import TaskRepository
from tabs import time_service as clock
from unified_v4.stability_preflight import ensure_test_profile_ready,TestProfileIntegrityError


class AtomicCacheAndClock(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,{'APPDATA':self.tmp.name});env.start();self.addCleanup(env.stop)
        argv=patch.object(sys,'argv',['tests','--test']);argv.start();self.addCleanup(argv.stop)
        from tabs.services import TaskService
        self.TaskService=TaskService
        def close_logger():
            import logging
            logger=logging.getLogger('TaskTimer')
            for handler in list(logger.handlers):handler.close();logger.removeHandler(handler)
        self.addCleanup(close_logger)
        self.db=DatabaseManager(Path(self.tmp.name)/'tasks.db')
        self.repo=TaskRepository(self.db)
        scope=patch.dict(clock._session_anchors,{},clear=True);scope.start();self.addCleanup(scope.stop)

    def test_failed_outer_create_does_not_leave_a_cache_ghost(self):
        with self.assertRaises(OSError):
            with self.db.command('failed batch'):
                self.repo.add(Task(task='Must disappear'))
                self.assertEqual(len(self.repo.get_all()),1)  # read own write
                raise OSError('injected interruption')
        self.assertEqual(self.db.load_tasks(),[])
        self.assertEqual(self.repo.get_all(),[])
        self.assertFalse(self.db.journal.available()['undo'])

    def test_failed_outer_update_keeps_old_cache_and_allows_retry(self):
        task=Task(task='Before');self.repo.add(task)
        with self.assertRaises(OSError):
            with self.db.command('failed edit'):
                edit=self.repo.get_by_id(task.id);edit.notes='rolled back'
                self.repo.update(edit)
                raise OSError('injected interruption')
        self.assertEqual(self.repo.get_by_id(task.id).notes,'')
        edit=self.repo.get_by_id(task.id);edit.notes='Committed retry';self.repo.update(edit)
        self.assertEqual(self.db.load_tasks()[0].notes,'Committed retry')

    def test_other_thread_cannot_read_uncommitted_cache(self):
        task=Task(task='Before');self.repo.add(task);observed=[]
        with self.db.command('atomic edit'):
            edit=self.repo.get_by_id(task.id);edit.notes='After';self.repo.update(edit)
            self.assertEqual(self.repo.get_by_id(task.id).notes,'After')
            reader=threading.Thread(target=lambda:observed.append(self.repo.get_by_id(task.id).notes))
            reader.start();reader.join(timeout=3)
            self.assertFalse(reader.is_alive())
            self.assertEqual(observed,[''])
        self.assertEqual(self.repo.get_by_id(task.id).notes,'After')

    def test_two_snapshots_from_same_repository_cannot_overwrite_each_other(self):
        task=Task(task='Before');self.repo.add(task)
        first=self.repo.get_by_id(task.id);stale=self.repo.get_by_id(task.id)
        first.notes='Newest committed note';self.repo.update(first)
        stale.client='Stale form edit'
        from tabs.change_journal import ChangeConflict
        with self.assertRaises(ChangeConflict):self.repo.update(stale)
        self.assertEqual(self.db.task_row(task.id)['notes'],'Newest committed note')

    def test_failed_stop_restores_original_monotonic_anchor(self):
        task=Task(task='Clock');tick=[100.0]
        with patch.object(clock,'_elapsed_clock',side_effect=lambda:tick[0]):
            self.TaskService.start_timer(task);self.repo.add(task)
            tick[0]=109.0
            with self.assertRaises(OSError):
                with self.db.command('failed stop'):
                    candidate=self.repo.get_by_id(task.id);self.TaskService.stop_timer(candidate)
                    self.repo.update(candidate)
                    raise OSError('injected interruption')
            tick[0]=113.0
            self.assertEqual(clock.active_session_seconds(task),13)
            self.assertEqual(self.repo.get_by_id(task.id).active_since,task.active_since)
            self.assertEqual(self.repo.get_by_id(task.id).time_spent,0)

    def test_failed_quick_start_does_not_leak_a_new_clock(self):
        task=Task(task='Uncommitted clock')
        with self.assertRaises(OSError):
            with self.db.command('failed quick start'):
                self.repo.add(task);self.TaskService.start_timer(task);self.repo.update(task)
                raise OSError('injected interruption')
        self.assertIsNone(clock.active_session_seconds(task))
        self.assertEqual(self.repo.get_all(),[])

    def test_caught_inner_error_still_rolls_back_entire_cache(self):
        with self.assertRaises(RuntimeError):
            with self.db.command('outer'):
                self.repo.add(Task(task='first'))
                try:
                    with self.db.command('inner'):
                        self.repo.add(Task(task='second'))
                        raise ValueError('injected interruption')
                except ValueError:pass
        self.assertEqual(self.repo.get_all(),[])
        self.assertEqual(self.db.load_tasks(),[])

    def test_reload_cannot_pair_old_content_with_newer_sql_version(self):
        task=Task(task='Before');self.repo.add(task)
        with closing(sqlite3.connect(self.db.db_file)) as db:
            db.execute('PRAGMA journal_mode=WAL')
        original=self.db._task_from_row
        changed=[]
        def concurrent_write(row):
            loaded=original(row)
            if not changed:
                changed.append(True)
                with closing(sqlite3.connect(self.db.db_file)) as db,db:
                    db.execute('UPDATE tasks SET notes=? WHERE id=?',('External change',task.id))
            return loaded
        with patch.object(self.db,'_task_from_row',side_effect=concurrent_write):
            self.repo.force_reload()
        stale=self.repo.get_by_id(task.id);stale.client='Local stale edit'
        from tabs.change_journal import ChangeConflict
        with self.assertRaises(ChangeConflict):self.repo.update(stale)
        self.assertEqual(self.db.task_row(task.id)['notes'],'External change')


class SemanticStartupGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='TaskTimer Recovery Проверка ');self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,{'APPDATA':self.tmp.name});env.start();self.addCleanup(env.stop)
        self.profile=Path(self.tmp.name)/'TaskTimer_TestSandbox';self.profile.mkdir()
        self.file=self.profile/'tasks_test.db';self.settings=self.profile/'settings_test.json'
        self.db=DatabaseManager(self.file)
        self.task=Task(task='Synthetic valid row');self.db.upsert_task(self.task)
        self.settings.write_text('{"tz_offset":3,"volume_level":50}',encoding='utf-8')

    def sql(self,query,args=()):
        with closing(sqlite3.connect(self.file)) as db,db:db.execute(query,args)

    def denied_without_writes(self):
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.profile.iterdir() if p.is_file()}
        with self.assertRaises(TestProfileIntegrityError):ensure_test_profile_ready(self.profile)
        after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.profile.iterdir() if p.is_file()}
        self.assertEqual(after,before)

    def test_dates_and_elapsed_are_rejected_before_host_import(self):
        for column,value in [('deadline','broken'),('agreed_deadline','2026-13-40'),
                             ('updated_at','tomorrow'),('active_since','invalid'),
                             ('time_spent',-1),('time_spent','not a number')]:
            with self.subTest(column=column,value=value):
                before=self.db.task_row(self.task.id)[column]
                self.sql('UPDATE tasks SET '+column+'=? WHERE id=?',(value,self.task.id))
                self.denied_without_writes()
                self.sql('UPDATE tasks SET '+column+'=? WHERE id=?',(before,self.task.id))

    def test_known_bad_setting_types_do_not_reach_qt(self):
        for data in [{'tz_offset':'oops'},{'tz_offset':99},{'volume_level':'loud'},
                     {'show_exit_warning':'false'},{'volume_level':-1}]:
            with self.subTest(data=data):
                self.settings.write_text(json.dumps(data),encoding='utf-8')
                self.denied_without_writes()

    def test_corrupt_journal_head_is_rejected_before_undo(self):
        self.sql("UPDATE v4_journal_heads SET image='['")
        self.denied_without_writes()

    def test_invalid_journal_snapshot_shape_is_rejected(self):
        with closing(sqlite3.connect(self.file)) as db:
            raw=db.execute('SELECT changes FROM v4_change_journal ORDER BY id DESC LIMIT 1').fetchone()[0]
        changes=json.loads(raw);changes[0]['after']=['not a row']
        self.sql('UPDATE v4_change_journal SET changes=?',(json.dumps(changes),))
        self.denied_without_writes()

    def test_incomplete_sqlite_schema_is_refused(self):
        self.sql('ALTER TABLE tasks RENAME TO original_tasks')
        self.sql('CREATE TABLE tasks (id TEXT, completed_dates TEXT, subtasks TEXT, history TEXT)')
        self.denied_without_writes()

    def test_valid_profile_with_legacy_nullable_and_unknown_settings_is_accepted(self):
        self.sql('UPDATE tasks SET deadline=NULL, agreed_deadline=NULL, updated_at=NULL')
        self.settings.write_text('{"tz_offset":"3.5","beta_channel":null,"future_extension":{"x":1}}')
        before=self.file.read_bytes();ensure_test_profile_ready(self.profile)
        self.assertEqual(self.file.read_bytes(),before)
