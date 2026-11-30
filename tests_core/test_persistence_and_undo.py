import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from tabs.database import DatabaseManager
from tabs.repository import TaskRepository
from tabs.models import Task
from tabs.change_journal import ChangeConflict


class PersistenceAndUndo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / 'tasks.db'
        self.db = DatabaseManager(self.file)
        self.repo = TaskRepository(self.db)

    def create(self, **kwargs):
        task = Task(task='Проверить 1С', deadline=datetime(2026, 11, 13, 19), **kwargs)
        self.repo.add(task)
        return task

    def test_save_active_subset_retains_archive_and_tombstone(self):
        active = self.create()
        archive = self.create(status='Завершено')
        tombstone = self.create(deleted=True)
        self.db.save_tasks([active])
        self.assertEqual({t.id for t in self.db.load_tasks()}, {active.id, archive.id, tombstone.id})
        self.db.save_tasks([])
        self.assertEqual(len(self.db.load_tasks()), 3)

    def test_commit_failure_does_not_publish_new_task(self):
        with patch.object(self.db, 'upsert_task', side_effect=sqlite3.OperationalError('disk full')):
            with self.assertRaises(sqlite3.OperationalError):
                self.create()
        self.assertEqual(self.repo.get_all(), [])
        self.assertEqual(self.db.load_tasks(), [])

    def test_invalid_deadline_cannot_report_a_success(self):
        task = Task(task='Without a date', deadline=None)
        with self.assertRaises(ValueError):
            self.repo.add(task)
        self.assertEqual(self.repo.get_all(), [])
        self.assertFalse(self.db.journal.available()['undo'])

    def test_reopen_archive_repopulates_active_cache(self):
        t = self.create(status='Завершено')
        t = self.repo.get_by_id(t.id)
        t.status = 'Ожидание'
        self.repo.update(t)
        self.assertEqual([x.id for x in self.repo.get_all()], [t.id])

    def test_failed_update_does_not_mutate_cache(self):
        task = self.create()
        edit = self.repo.get_by_id(task.id)
        edit.notes = 'не сохранено'
        with patch.object(self.db, 'upsert_task', side_effect=sqlite3.OperationalError('disk full')):
            with self.assertRaises(sqlite3.OperationalError):
                self.repo.update(edit)
        self.assertEqual(self.repo.get_by_id(task.id).notes, '')

    def test_stale_repository_update_rejected(self):
        t = self.create()
        other = TaskRepository(DatabaseManager(self.file))
        a, b = self.repo.get_by_id(t.id), other.get_by_id(t.id)
        a.notes = 'Изменение A'; self.repo.update(a)
        b.notes = 'Изменение B'
        with self.assertRaises(ChangeConflict):
            other.update(b)
        self.assertEqual(self.db.load_tasks()[0].notes, 'Изменение A')

    def test_create_update_delete_chain_and_redo_after_restart(self):
        t = self.create()
        edit = self.repo.get_by_id(t.id); edit.notes = 'Важная заметка'; edit.subtasks = [{'text': 'Пункт', 'done': True}]
        self.repo.update(edit)
        self.repo.delete(t.id)
        db = DatabaseManager(self.file)
        for _ in range(3):
            self.assertIsNotNone(db.journal.undo())
        self.assertEqual(db.load_tasks(), [])
        for _ in range(3):
            self.assertIsNotNone(db.journal.redo())
        restored = db.load_tasks()[0]
        self.assertTrue(restored.deleted)
        self.assertEqual(restored.notes, 'Важная заметка')
        self.assertEqual(restored.subtasks, [{'text': 'Пункт', 'done': True}])

    def test_notes_and_templates_can_be_restored_with_same_id(self):
        n = self.db.add_note('Клиент', '<b>Текст</b>')
        self.db.update_note_title(n, 'Новое имя')
        self.db.delete_note(n)
        self.db.journal.undo(); self.db.journal.undo()
        self.assertEqual(self.db.get_notes(), [(n, 'Клиент', '<b>Текст</b>')])
        template = self.db.add_template('Шаблон', 'Задача', 1.5, '#123456')
        self.db.delete_template(template); self.db.journal.undo()
        self.assertEqual(self.db.get_templates()[0][0], template)

    def test_failed_batch_rolls_back_every_row_and_history(self):
        with self.assertRaises(ValueError):
            self.db.save_tasks([Task(task='valid'), Task(deadline=None)])
        self.assertEqual(self.db.load_tasks(), [])
        self.assertFalse(self.db.journal.available()['undo'])

    def test_external_sync_conflict_changes_nothing_on_undo(self):
        t = self.create()
        with closing(sqlite3.connect(self.file)) as conn, conn:
            conn.execute('UPDATE tasks SET notes=? WHERE id=?', ('Из облака', t.id))
        with self.assertRaises(ChangeConflict):
            self.db.journal.undo()
        self.assertEqual(self.db.load_tasks()[0].notes, 'Из облака')
        self.assertTrue(self.db.journal.available()['undo'])

    def test_new_edit_abandons_redo_branch(self):
        t = self.create(); self.db.journal.undo()
        self.db.add_note('Другая ветвь')
        self.assertFalse(self.db.journal.available()['redo'])
        self.assertIsNone(self.db.journal.redo())

    def test_multi_record_command_atomic_undo(self):
        with self.db.command('Пакет изменений', actor='athena'):
            self.db.add_note('Заметка')
            self.db.upsert_task(Task(task='Задача'))
        self.db.journal.undo()
        self.assertEqual(self.db.load_tasks(), [])
        self.assertEqual(self.db.get_notes(), [])

    def test_connections_close_and_database_can_be_replaced(self):
        self.create(); self.db.get_notes(); self.db.get_templates(); self.db.load_tasks()
        moved = self.file.with_suffix('.moved')
        self.file.rename(moved); moved.rename(self.file)
        self.assertEqual(len(self.db.load_tasks()), 1)

    def test_system_event_does_not_destroy_redo_or_occupy_user_undo(self):
        task=self.create()
        self.db.journal.undo()
        with self.db.command('System metadata',actor='system'):
            self.db.add_note('Automatic entry')
        self.assertTrue(self.db.journal.available()['redo'])
        self.assertFalse(self.db.journal.available()['undo'])
        self.db.journal.redo()
        self.assertEqual(len(self.db.load_tasks()),1)

    def test_process_crash_rolls_back_data_and_journal_together(self):
        import subprocess, sys
        script = '''from tabs.database import DatabaseManager
from tabs.models import Task
import os,sys
db=DatabaseManager(sys.argv[1])
with db.command('Interrupted'):
 db.upsert_task(Task(task='not committed'))
 os._exit(42)
'''
        p = subprocess.run([sys.executable, '-c', script, str(self.file)], check=False)
        self.assertEqual(p.returncode, 42)
        self.assertEqual(self.db.load_tasks(), [])
        self.assertFalse(self.db.journal.available()['undo'])


if __name__ == '__main__':
    unittest.main()
