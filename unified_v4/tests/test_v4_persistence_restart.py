"""Persistence checks with completely ephemeral data; no real TEST data read/written."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path


class TimerAndPersistenceRestartTests(unittest.TestCase):
    def test_time_service_survives_simulated_process_restart(self):
        from tabs.models import Task
        from tabs.time_service import get_timer_state
        start = (datetime.now() - timedelta(seconds=125)).strftime('%Y-%m-%d %H:%M:%S')
        task = Task(task='isolated', status='В работе', active_since=start, time_spent=10)
        state = get_timer_state(task, 0)
        self.assertEqual(state.mode, 'working')
        self.assertGreaterEqual(state.seconds, 125)
        self.assertLess(state.seconds, 160)
        recovered = Task(task=task.task, id=task.id, status=task.status,
                         active_since=task.active_since, time_spent=task.time_spent)
        later_state = get_timer_state(recovered, 0)
        self.assertEqual(later_state.mode, 'working')
        self.assertGreaterEqual(later_state.seconds, state.seconds)

    def test_real_repository_round_trip_in_ephemeral_subprocess(self):
        # Running original tabs.database loads Windows/Qt logger. Isolate it in
        # a separate process with its own temporary APPDATA. Never touch real
        # %APPDATA%/TaskTimer_TestSandbox, even on GUI smoke test runs.
        code = r'''
import os, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.argv.append('--test')
from tabs.database import DatabaseManager
from tabs.models import Task
from tabs.repository import TaskRepository
from tabs.time_service import get_timer_state
base = Path(os.environ['APPDATA']) / 'TaskTimer_TestSandbox'
base.mkdir(parents=True, exist_ok=True)
db_file = base / 'tasks_test.db'
repo = TaskRepository(DatabaseManager(str(db_file)))
entry = Task(client='1C', task='Проверка после рестарта',
             deadline=datetime.now()+timedelta(hours=1), notes='Тест', status='Ожидание')
repo.add(entry)
loaded = TaskRepository(DatabaseManager(str(db_file))).get_by_id(entry.id)
assert loaded is not None and loaded.notes == 'Тест'
loaded.status='В работе'
loaded.active_since=(datetime.now()-timedelta(seconds=40)).strftime('%Y-%m-%d %H:%M:%S')
repo.update(loaded)
reloaded = TaskRepository(DatabaseManager(str(db_file))).get_by_id(entry.id)
assert reloaded is not None and reloaded.status=='В работе'
assert reloaded.active_since == loaded.active_since
assert get_timer_state(reloaded, 0).seconds >= 38
reloaded.status='Завершено'
reloaded.active_since=''
repo.update(reloaded)
final_repo = TaskRepository(DatabaseManager(str(db_file)))
assert all(t.id != entry.id for t in final_repo.get_all())
assert any(t.id == entry.id for t in final_repo.get_archive())
print('PASS  Actual TEST task repository add/reload/work/archive, isolated APPDATA')
'''
        with tempfile.TemporaryDirectory(prefix='tt4-repository-test-') as tmp:
            env = os.environ.copy()
            env['APPDATA'] = tmp
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            # Working dir is the DEV checkout root; no source modifications.
            root = Path(__file__).resolve().parents[2]
            result = subprocess.run(
                [sys.executable, '-B', '-c', code], cwd=root, env=env,
                capture_output=True, text=True, timeout=35, check=False,
            )
            self.assertEqual(result.returncode, 0,
                             f'Actual repository isolated smoke failed:\n{result.stdout}\n{result.stderr}')

if __name__ == '__main__':
    unittest.main()
