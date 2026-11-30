import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from unified_v4 import runtime
from tabs.database import DatabaseManager
from tabs.models import Task


class RuntimeBoundary(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)

    def test_source_dev_and_production_roots_distinguished_without_cwd(self):
        self.assertTrue(runtime.dev_root_allowed(Path(self.tmp.name)/'TaskTimer-4-DEV'))
        self.assertFalse(runtime.dev_root_allowed(Path(self.tmp.name)/'TaskTimer'))

    def test_frozen_requires_exact_dev_marker(self):
        root=Path(self.tmp.name)
        with patch.object(sys,'frozen',True,create=True),patch.object(sys,'_MEIPASS',str(root),create=True):
            self.assertFalse(runtime.dev_root_allowed(root))
            marker=root/'tasktimer-v4-runtime.json'
            marker.write_text(json.dumps({'application':'TaskTimer','version':'4.0','channel':'DEV','profile':'TaskTimer_TestSandbox'}))
            self.assertTrue(runtime.dev_root_allowed(root))
            self.assertFalse(runtime.dev_root_allowed(root/'other'))
            marker.write_text('{}');self.assertFalse(runtime.dev_root_allowed(root))

    def test_second_process_refused_before_restore_and_lock_released(self):
        env={**os.environ,'APPDATA':self.tmp.name}
        script='from unified_v4.runtime import test_profile_lock\nwith test_profile_lock(): print("acquired")'
        with patch.dict(os.environ,env),runtime.test_profile_lock():
            p=subprocess.run([sys.executable,'-c',script],env=env,capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
        p=subprocess.run([sys.executable,'-c',script],env=env,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)

    def test_replaced_database_symlink_cannot_write_production(self):
        profile=Path(self.tmp.name)/'TaskTimer_TestSandbox';profile.mkdir()
        outside=Path(self.tmp.name)/'production.db'
        production=DatabaseManager(outside);production.upsert_task(Task(task='untouched'))
        with patch.dict(os.environ,{'APPDATA':self.tmp.name}):
            db=DatabaseManager(profile/'tasks_test.db',test_profile=profile)
            Path(db.db_file).unlink()
            try:Path(db.db_file).symlink_to(outside)
            except OSError:self.skipTest('Symlink privilege unavailable')
            before=outside.read_bytes()
            with self.assertRaises(OSError):db.upsert_task(Task(task='must not reach production'))
            self.assertEqual(outside.read_bytes(),before)


if __name__=='__main__':unittest.main()
