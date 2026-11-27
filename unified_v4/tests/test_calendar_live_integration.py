"""Real TaskTimer calendar projection, isolation and source contracts (no Qt runtime)."""
from __future__ import annotations

import ast
from datetime import date, datetime
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from unified_v4.calendar_live_model import project_calendar_tasks
from unified_v4 import calendar_live_access as integration

ROOT = Path(__file__).resolve().parents[2]


def task(**changes):
    defaults = dict(id='abc', task='Обновить 1С', client='Клиент',
                    deadline=datetime(2026, 11, 11, 10, 0), status='Ожидание',
                    completed_dates=[], deleted=False)
    defaults.update(changes)
    return SimpleNamespace(**defaults)


class CalendarModelTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 7, 12)

    def project(self, live=(), archive=()):
        return project_calendar_tasks(live, archive, now=self.now)

    def test_empty_database(self):
        self.assertEqual(self.project(), [])

    def test_waiting_and_running_dates_and_time(self):
        results = self.project([task(id='1'), task(id='2', status='В работе')])
        self.assertEqual([(r.task_id, r.state, r.day, r.time) for r in results],
                         [('1', 'planned', date(2026, 11, 11), '10:00'),
                          ('2', 'active', date(2026, 11, 11), '10:00')])

    def test_expired_task_is_marked_due_regardless_of_base_status(self):
        results = self.project([task(id='wait', deadline=datetime(2026, 11, 6)),
                                task(id='run', status='В работе', deadline=datetime(2026, 11, 5))])
        self.assertEqual([r.state for r in results], ['due', 'due'])

    def test_exact_deadline_is_not_yet_overdue(self):
        self.assertEqual(self.project([task(deadline=self.now)])[0].state, 'planned')

    def test_deleted_tasks_do_not_appear(self):
        self.assertEqual(self.project([task(deleted=True)], [task(id='x', deleted=True)]), [])

    def test_archived_dates_and_active_deadline_are_both_present(self):
        live = task(completed_dates=['2026-11-01'], status='Ожидание')
        archived = task(completed_dates=['2026-11-01'], status='Ожидание')
        result = self.project([live], [archived])
        self.assertEqual([(r.day, r.state) for r in result],
                         [(date(2026, 11, 1), 'complete'), (date(2026, 11, 11), 'planned')])

    def test_completed_dates_with_legacy_format(self):
        rows = self.project([], [task(status='Завершено', completed_dates=['03.11.2026', '2026-11-05'])])
        self.assertEqual([r.day for r in rows], [date(2026, 11, 3), date(2026, 11, 5)])
        self.assertTrue(all(r.archived and r.state == 'complete' for r in rows))

    def test_invalid_dates_and_duplicate_days_ignored(self):
        rows = self.project([], [task(status='Завершено', completed_dates=['bad', '31.02.2026',
                                                                          '2026-11-02', '2026-11-02'])])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].day, date(2026, 11, 2))

    def test_closed_without_completion_date_explicitly_marks_deadline(self):
        rows = self.project([], [task(status='Выполнено')])
        self.assertEqual(len(rows), 1)
        self.assertIn('фактическая дата закрытия неизвестна', rows[0].detail)

    def test_active_and_archive_entries_not_duplicated(self):
        rows = self.project([task(id='42')], [task(id='42')])
        self.assertEqual(len(rows), 1)

    def test_invalid_deadline_is_not_invented(self):
        self.assertEqual(self.project([task(deadline='not-a-date')]), [])

    def test_projection_never_mutates_original_tasks(self):
        original = task(completed_dates=['2026-11-01'])
        snapshot = original.__dict__.copy()
        self.project([original], [original])
        self.assertEqual(original.__dict__, snapshot)

    def test_no_note_content_leaks_into_calendar(self):
        secret = 'SECRET_USER_NOTE_FOR_CALENDAR_TEST'
        rows = self.project([task(notes=secret)])
        self.assertNotIn(secret, str(rows))

    def test_two_tasks_on_same_date_are_distinct(self):
        rows = self.project([task(id='first'), task(id='second')])
        self.assertEqual(len({r.id for r in rows}), 2)


class CalendarIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp_root = Path(temp.name)
        self.root = self.temp_root / 'TaskTimer-4-DEV'
        self.root.mkdir()
        profile = self.temp_root / 'Roaming' / 'TaskTimer_TestSandbox'
        profile.mkdir(parents=True)
        self.db = profile / 'tasks_test.db'
        self.calls = []
        self.repo = SimpleNamespace(db=SimpleNamespace(db_file=str(self.db)),
                                    get_all=self.get_all, get_archive=self.get_archive)
        self.host = SimpleNamespace(app_dir=str(profile), db_file=str(self.db),
                                    task_repo=self.repo, is_test_mode=True)

    def get_all(self):
        self.calls.append('get_all')
        return [task()]

    def get_archive(self):
        self.calls.append('get_archive')
        return [task(status='Завершено', completed_dates=['2026-11-04'], id='x')]

    def attempt(self, *, argv=None):
        with patch.object(integration, '__file__', str(self.root / 'unified_v4' / 'calendar_live_access.py')), \
             patch('pathlib.Path.cwd', return_value=self.root), \
             patch.dict(os.environ, {'APPDATA': str(self.db.parent.parent)}), \
             patch('sys.argv', ['TaskTimer.py', '--test'] if argv is None else argv):
            return integration.load_test_calendar_events(self.host, self.repo)

    def test_valid_profile_reads_only_two_existing_repository_methods(self):
        self.assertEqual(len(self.attempt()), 2)
        self.assertEqual(self.calls, ['get_all', 'get_archive'])

    def test_non_test_host_is_blocked_without_reads(self):
        self.host.is_test_mode = False
        with self.assertRaisesRegex(RuntimeError, 'requires active'):
            self.attempt()
        self.assertFalse(self.calls)

    def test_missing_test_switch_is_blocked(self):
        with self.assertRaisesRegex(RuntimeError, 'requires active'):
            self.attempt(argv=['TaskTimer.py', '--normal'])
        self.assertFalse(self.calls)

    def test_non_test_path_blocked(self):
        self.host.db_file = str(self.temp_root / 'Roaming' / 'TaskTimer' / 'tasks.db')
        with self.assertRaisesRegex(RuntimeError, 'host database differs'):
            self.attempt()
        self.assertFalse(self.calls)

    def test_foreign_repository_blocked(self):
        self.host.task_repo = SimpleNamespace(db=self.repo.db)
        with self.assertRaisesRegex(RuntimeError, 'foreign repository'):
            self.attempt()
        self.assertFalse(self.calls)

    def test_source_has_no_new_services_or_writes(self):
        for path in (ROOT / 'unified_v4' / 'calendar_live_model.py',
                     ROOT / 'unified_v4' / 'calendar_live_access.py',
                     ROOT / 'unified_v4' / 'calendar_live_integration.py'):
            content = path.read_text(encoding='utf-8')
            ast.parse(content)
            for text in ('sqlite3.connect', 'DatabaseManager(', 'TaskRepository(',
                         'upsert_task(', 'save_tasks(', 'delete(', 'get_all_with_deleted('):
                self.assertNotIn(text, content)

    def test_wiring_and_standalone_preview_unchanged(self):
        source = (ROOT / 'unified_v4' / 'workspace.py').read_text(encoding='utf-8')
        self.assertIn("'calendar': CalendarLiveV4(task_repo, main_win)", source)
        self.assertIn("self.screens['calendar'].refresh_live_data(return_to_today=True)", source)
        self.assertIn('self._open_calendar_task', source)
        self.assertIn('page.setStyleSheet(CALENDAR_STYLE)', source)
        preview = (ROOT / 'visual_calendar_v4' / 'window.py').read_text(encoding='utf-8')
        self.assertIn('EVENTS, select_events', preview)
        self.assertNotIn('TaskRepository', preview)


if __name__ == '__main__':
    unittest.main()
