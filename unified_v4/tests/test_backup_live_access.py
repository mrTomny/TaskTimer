"""Real SQLite and filesystem backup/restore tests, isolated in temp profile."""
import json
import os
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tabs.database import DatabaseManager
from tabs.models import Task

from unified_v4 import backup_live_access as backup


class BackupIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.profile = Path(self.tmp.name) / 'TaskTimer_TestSandbox'
        self.profile.mkdir()
        self.host = SimpleNamespace(app_dir=str(self.profile))
        env_patch = patch.dict(os.environ, {'APPDATA': self.tmp.name})
        env_patch.start(); self.addCleanup(env_patch.stop)
        self.db = self.profile / 'tasks_test.db'
        self.settings = self.profile / 'settings_test.json'
        self.settings.write_text(json.dumps({'volume_level': 33, 'unknown': 'preserved'}), 'utf-8')
        # sqlite3.Connection.__exit__ commits, but does NOT close the file.
        # Windows prevents replacing or removing the DB while a handle is open.
        DatabaseManager(self.db).upsert_task(Task(id='one', task='before'))
        self.guard = patch.object(backup, 'check_test_settings_access', return_value=self.settings)
        self.guard.start(); self.addCleanup(self.guard.stop)
        self.launch_guard = patch.object(backup, 'verify_test_launch_context', return_value=self.profile)
        self.launch_guard.start(); self.addCleanup(self.launch_guard.stop)

    def _row(self):
        with closing(sqlite3.connect(self.db)) as conn:
            return conn.execute('SELECT task FROM tasks WHERE id=?', ('one',)).fetchone()[0]

    def _change(self, value):
        with closing(sqlite3.connect(self.db)) as conn:
            with conn:
                conn.execute('UPDATE tasks SET task=? WHERE id=?', (value, 'one'))

    def test_coherent_backup_stage_then_restart_restore_with_safety(self):
        first = backup.create_test_backup(self.host)
        self.assertIn(first, backup.list_test_backups(self.host))
        self.assertEqual(backup._validate_snapshot(self.profile/'Backups'/first)['kind'], 'TEST')
        self._change('after')
        self.settings.write_text(json.dumps({'volume_level': 87}), 'utf-8')
        backup.stage_test_restore(self.host, first)
        self.assertEqual(self._row(), 'after')  # Staging never touches open DB.
        self.assertEqual(backup.apply_pending_test_restore(), True)
        self.assertEqual(self._row(), 'before')
        self.assertEqual(json.loads(self.settings.read_text('utf-8'))['volume_level'], 33)
        safety = [p for p in (self.profile/'Backups').iterdir() if backup.SAFETY_RE.fullmatch(p.name)]
        self.assertEqual(len(safety), 1)
        backup._validate_snapshot(safety[0], 'SAFETY')
        self.assertFalse((self.profile/backup.PENDING).exists())
        self.assertFalse(backup.apply_pending_test_restore())

    def test_corrupt_backup_refused_without_mutating_originals(self):
        first = backup.create_test_backup(self.host)
        directory = self.profile/'Backups'/first
        (directory/'settings_test.json').write_text('!!!', 'utf-8')
        with self.assertRaises(backup.BackupAccessError):
            backup.stage_test_restore(self.host, first)
        self.assertEqual(self._row(), 'before')
        self.assertFalse((self.profile/backup.PENDING).exists())

    def test_malicious_selection_and_repeat_stage_rejected(self):
        first = backup.create_test_backup(self.host)
        for candidate in ('../tasks.db', r'..\tasks.db', 'V4-SAFETY-20260101T000000-deadbeef', ''):
            with self.subTest(candidate=candidate), self.assertRaises(backup.BackupAccessError):
                backup.stage_test_restore(self.host, candidate)
        backup.stage_test_restore(self.host, first)
        with self.assertRaises(backup.BackupAccessError):
            backup.stage_test_restore(self.host, first)

    def test_unfinished_apply_recovers_preimage_on_next_launch(self):
        first = backup.create_test_backup(self.host)
        backup.stage_test_restore(self.host, first)
        self._change('current')
        safety = backup._make_snapshot(self.profile, 'SAFETY')
        marker = self.profile/backup.PENDING/backup.MARKER
        backup._write_json(marker, {'safety': safety.name})
        self._change('partial')
        with self.assertRaisesRegex(backup.BackupAccessError, 'предыдущие TEST-данные'):
            backup.apply_pending_test_restore()
        self.assertEqual(self._row(), 'current')
        self.assertFalse((self.profile/backup.PENDING).exists())

    def test_failed_second_replace_rolls_back_original_pair(self):
        first = backup.create_test_backup(self.host)
        self._change('current')
        self.settings.write_text(json.dumps({'volume_level': 66}), 'utf-8')
        backup.stage_test_restore(self.host, first)
        original_replace = backup.os.replace
        did_fail = {'once': False}

        def reject_settings_one_time(src, dst):
            if str(dst) == str(self.settings) and not did_fail['once']:
                did_fail['once'] = True
                raise OSError('simulated disk failure')
            return original_replace(src, dst)

        with patch.object(backup.os, 'replace', side_effect=reject_settings_one_time):
            with self.assertRaisesRegex(backup.BackupAccessError, 'прежние TEST-данные возвращены'):
                backup.apply_pending_test_restore()
        self.assertTrue(did_fail['once'])
        self.assertEqual(self._row(), 'current')
        self.assertEqual(json.loads(self.settings.read_text('utf-8'))['volume_level'], 66)
        self.assertFalse((self.profile / backup.PENDING).exists())

    def test_reject_when_test_database_missing(self):
        self.db.unlink()
        with self.assertRaises(backup.BackupAccessError):
            backup.create_test_backup(self.host)
        self.assertEqual(list(self.profile.glob('Backups/V4-TEST-*')), [])

    def test_backup_folder_symlink_to_outside_is_blocked(self):
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        link = self.profile / 'Backups'
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('Filesystem does not allow test junctions/symlinks')
        with self.assertRaises(backup.BackupAccessError):
            backup.create_test_backup(self.host)
        self.assertFalse(any(outside.iterdir()))

    def test_launcher_restores_before_importing_core(self):
        root = Path(__file__).resolve().parents[2]
        launcher = (root / 'unified_v4' / 'launcher.py').read_text('utf-8')
        self.assertLess(launcher.index('restored = apply_pending_test_restore()'),
                        launcher.index('from .host import V4Host'))
        integration = (root / 'unified_v4' / 'settings_live_integration.py').read_text('utf-8')
        self.assertIn('BackupActionsV4(self._test_host)', integration)
        self.assertIn('CloudBackupActionsV4', integration)  # Real account controls are attached.

    def test_real_launch_guard_fails_outside_user_dev_mode(self):
        self.launch_guard.stop()
        try:
            with self.assertRaises(backup.BackupAccessError):
                backup.verify_test_launch_context()
        finally:
            self.launch_guard.start()

    def test_existing_wal_is_coherently_captured(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            with conn:
                conn.execute('UPDATE tasks SET task=? WHERE id=?', ('WAL value', 'one'))
            # The committed WAL must remain visible during online backup.
            backup_name = backup.create_test_backup(self.host)
        with closing(sqlite3.connect(self.profile/'Backups'/backup_name/'tasks_test.db')) as db:
            self.assertEqual(db.execute('SELECT task FROM tasks').fetchone()[0], 'WAL value')


if __name__=='__main__':
    unittest.main()
