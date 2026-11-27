"""Archive V4 live TEST integration: pure mapping and isolation checks.

No Qt or existing user database required. Source-based checks ensure that the
standalone approved archive preview is still independent and read-only.
"""
from __future__ import annotations
import ast
from datetime import datetime, date
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from unified_v4.archive_live_model import records_from_tasks
from unified_v4 import archive_live_integration as integration

ROOT = Path(__file__).resolve().parents[2]


def task(**fields):
    values = dict(id='abc', client='Клиент', task='Задача',
                  deadline=datetime(2026, 11, 1), status='Ожидание',
                  completed_dates=[], history=[], time_spent=0, deleted=False)
    values.update(fields)
    return SimpleNamespace(**values)


class ArchiveLiveMappingTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(records_from_tasks([]), [])

    def test_active_without_completed_events_is_not_archived(self):
        self.assertEqual(records_from_tasks([task()]), [])

    def test_completed_cycles_even_if_task_returned_to_waiting(self):
        records = records_from_tasks([task(completed_dates=['02.09.2026', '11.10.2026'])])
        self.assertEqual([row.completed for row in records], [date(2026, 10, 11), date(2026, 9, 2)])
        self.assertEqual(len({row.key for row in records}), 2)

    def test_final_completion_falls_back_to_deadline(self):
        records = records_from_tasks([task(status='Завершено', time_spent=3720)])
        self.assertEqual(records[0].completed, date(2026, 11, 1))
        self.assertEqual(records[0].minutes, 62)

    def test_legacy_other_closed_status(self):
        for status in ('Успешно', 'Выполнено'):
            with self.subTest(status=status):
                self.assertEqual(len(records_from_tasks([task(status=status)])), 1)

    def test_history_spent_minutes_parsed(self):
        history = [SimpleNamespace(timestamp=datetime(2026, 10, 30, 13, 45),
                                   action='Этап завершен [Затрачено: 1ч 35м]')]
        rows = records_from_tasks([task(history=history)])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].minutes, 95)
        self.assertEqual(rows[0].completed, date(2026, 10, 30))

    def test_overlapping_completed_date_deduplicated(self):
        history = [SimpleNamespace(timestamp=datetime(2026, 10, 30), action='Затрачено: 12м')]
        rows = records_from_tasks([task(completed_dates=['30.10.2026'], history=history)])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].minutes, 12)

    def test_deleted_tasks_excluded(self):
        self.assertEqual(records_from_tasks([task(status='Завершено', deleted=True)]), [])

    def test_invalid_date_skipped(self):
        self.assertEqual(records_from_tasks([task(completed_dates=['31.02.2026'])]), [])

    def test_task_object_is_not_mutated(self):
        original = task(completed_dates=['03.11.2026'], time_spent=123)
        before = original.__dict__.copy()
        records_from_tasks([original])
        self.assertEqual(original.__dict__, before)

    def test_labels_and_unique_ids(self):
        records = records_from_tasks([task(id='1', client='ООО «Тест»', task='Обновление 1С',
                                         completed_dates=['03.11.2026']),
                                      task(id='2', completed_dates=['03.11.2026'])])
        self.assertEqual(len({r.key for r in records}), 2)
        self.assertEqual(records[1].client if records[1].key.startswith('1:') else records[0].client, 'ООО «Тест»')


class ArchiveTestIsolation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.basedir = Path(self.temp.name)
        self.root = self.basedir / 'TaskTimer-4-DEV'
        self.root.mkdir()
        self.testdir = self.basedir / 'Roaming' / 'TaskTimer_TestSandbox'
        self.testdir.mkdir(parents=True)
        self.db_path = self.testdir / 'tasks_test.db'
        self.called = []
        self.repo = SimpleNamespace(db=SimpleNamespace(db_file=str(self.db_path)),
                                    get_archive=self.get_archive)
        self.host = SimpleNamespace(is_test_mode=True, app_dir=str(self.testdir),
                                    db_file=str(self.db_path), task_repo=self.repo)

    def get_archive(self):
        self.called.append(True)
        return [task(status='Завершено')]

    def attempt(self):
        with patch.object(integration, '__file__', str(self.root / 'unified_v4' / 'archive_live_integration.py')), \
             patch('pathlib.Path.cwd', return_value=self.root), \
             patch.dict(os.environ, {'APPDATA': str(self.testdir.parent)}), \
             patch('sys.argv', ['TaskTimer.py', '--test']):
            return integration.load_test_archive_records(self.host, self.repo)

    def test_correct_test_profile_is_read_only(self):
        self.assertEqual(len(self.attempt()), 1)
        self.assertEqual(self.called, [True])

    def test_production_mode_blocked_before_any_read(self):
        self.host.is_test_mode = False
        with self.assertRaisesRegex(RuntimeError, 'test mode'):
            self.attempt()
        self.assertFalse(self.called)

    def test_normal_db_path_is_blocked_before_any_read(self):
        self.host.db_file = str(self.testdir.parent / 'TaskTimer' / 'tasks.db')
        with self.assertRaisesRegex(RuntimeError, 'host database mismatch'):
            self.attempt()
        self.assertFalse(self.called)

    def test_foreign_repository_blocked_before_any_read(self):
        self.host.task_repo = SimpleNamespace(db=self.repo.db)
        with self.assertRaisesRegex(RuntimeError, 'foreign repository'):
            self.attempt()
        self.assertFalse(self.called)

    def test_foreign_profile_blocked(self):
        self.host.app_dir = str(self.testdir.parent / 'TaskTimer')
        with self.assertRaisesRegex(RuntimeError, 'test profile mismatch'):
            self.attempt()
        self.assertFalse(self.called)

    def test_bridge_has_no_write_calls(self):
        src = (ROOT / 'unified_v4' / 'archive_live_integration.py').read_text('utf-8')
        tree = ast.parse(src)
        self.assertNotIn('sqlite3.connect', src)
        self.assertNotIn('upsert_task', src)
        self.assertNotIn('save_tasks', src)
        self.assertNotIn('get_all_with_deleted', src)
        self.assertIn('task_repo.get_archive()', src)
        self.assertTrue(any(isinstance(node, ast.FunctionDef) and
                            node.name == 'load_test_archive_records' for node in ast.walk(tree)))

    def test_standalone_archive_keeps_demonstration_records(self):
        src = (ROOT / 'visual_archive_v4' / 'window.py').read_text('utf-8')
        self.assertIn('self._records = RECORDS', src)
        self.assertIn('self.visible_records = filter_records(', src)
        self.assertIn('self._live_archive = False', src)
        self.assertIn("set_live_records(self, records, *, profile='TEST')", src)
        self.assertNotIn('task_repo.', src)


if __name__ == '__main__':
    unittest.main()
