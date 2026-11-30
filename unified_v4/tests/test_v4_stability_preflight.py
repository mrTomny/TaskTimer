"""Regression for read-only TEST startup protection, no user profile writes."""
from __future__ import annotations

import hashlib
from contextlib import closing
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tabs.database import DatabaseManager
from tabs.models import Task

from unified_v4.stability_preflight import (
    TestProfileIntegrityError, ensure_test_profile_ready,
)


class ReadOnlyTestProfileSmoke(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='tt4-preflight-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / 'TaskTimer_TestSandbox'
        self.prod = self.base / 'TaskTimer'
        self.prod.mkdir()
        (self.prod / 'tasks.db').write_bytes(b'NEVER_TOUCH_PRODUCTION')
        self.prod_before = (self.prod / 'tasks.db').read_bytes()
        env = patch.dict(os.environ, {'APPDATA': str(self.base)})
        env.start()
        self.addCleanup(env.stop)

    def test_first_run_missing_directory_does_not_create_anything(self):
        ensure_test_profile_ready(self.root)
        self.assertFalse(self.root.exists())
        self.assertEqual((self.prod / 'tasks.db').read_bytes(), self.prod_before)

    def test_accepts_valid_db_and_settings_without_writing(self):
        self.root.mkdir()
        settings = self.root / 'settings_test.json'
        settings.write_text('{"tz_offset": 3, "show_exit_warning": true}', encoding='utf-8')
        database = self.root / 'tasks_test.db'
        DatabaseManager(database).upsert_task(Task(id='test', task='Valid TEST'))
        before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in self.root.iterdir()}
        ensure_test_profile_ready(self.root)
        after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.root.iterdir()}
        self.assertEqual(before, after)
        self.assertEqual((self.prod / 'tasks.db').read_bytes(), self.prod_before)

    def test_corrupt_settings_stop_without_replacement(self):
        self.root.mkdir()
        settings = self.root / 'settings_test.json'
        invalid = b'{"tz_offset": '
        settings.write_bytes(invalid)
        with self.assertRaisesRegex(TestProfileIntegrityError, 'settings_test.json'):
            ensure_test_profile_ready(self.root)
        self.assertEqual(settings.read_bytes(), invalid)
        self.assertEqual((self.prod / 'tasks.db').read_bytes(), self.prod_before)

    def test_list_settings_not_accepted(self):
        self.root.mkdir()
        (self.root / 'settings_test.json').write_text('[]', encoding='utf-8')
        with self.assertRaises(TestProfileIntegrityError):
            ensure_test_profile_ready(self.root)

    def test_corrupt_sqlite_is_not_replaced(self):
        self.root.mkdir()
        database = self.root / 'tasks_test.db'
        payload = b'broken sqlite!' * 25
        database.write_bytes(payload)
        with self.assertRaises(TestProfileIntegrityError):
            ensure_test_profile_ready(self.root)
        self.assertEqual(database.read_bytes(), payload)
        self.assertEqual((self.prod / 'tasks.db').read_bytes(), self.prod_before)

    def test_zero_length_sqlite_is_not_recreated(self):
        self.root.mkdir()
        database = self.root / 'tasks_test.db'
        database.touch()
        with self.assertRaises(TestProfileIntegrityError):
            ensure_test_profile_ready(self.root)
        self.assertEqual(database.stat().st_size, 0)

    def test_bad_task_json_does_not_get_silently_skipped(self):
        self.root.mkdir()
        database = self.root / 'tasks_test.db'
        DatabaseManager(database).upsert_task(Task(id='broken', task='Synthetic row'))
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("UPDATE tasks SET completed_dates='[' WHERE id='broken'")
        before = hashlib.sha256(database.read_bytes()).hexdigest()
        with self.assertRaisesRegex(TestProfileIntegrityError, 'completed_dates'):
            ensure_test_profile_ready(self.root)
        self.assertEqual(hashlib.sha256(database.read_bytes()).hexdigest(), before)

    def test_wrong_profile_refused(self):
        with self.assertRaises(TestProfileIntegrityError):
            ensure_test_profile_ready(self.prod)
        self.assertEqual((self.prod / 'tasks.db').read_bytes(), self.prod_before)

    def test_symlinked_database_refused_when_supported(self):
        self.root.mkdir()
        outside = self.base / 'elsewhere.db'
        with closing(sqlite3.connect(outside)) as db:
            db.execute('CREATE TABLE t (id INTEGER)')
        link = self.root / 'tasks_test.db'
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest('System does not permit symlinks')
        with self.assertRaises(TestProfileIntegrityError):
            ensure_test_profile_ready(self.root)

    def test_live_launcher_checks_before_gui_and_host(self):
        source = (Path(__file__).resolve().parents[1] / 'launcher.py').read_text(encoding='utf-8')
        self.assertIn('ensure_profile_ready(spec)', source)
        self.assertLess(source.index('ensure_profile_ready(spec)'),
                        source.index('from .host import V4Host'))


if __name__ == '__main__':
    unittest.main()
