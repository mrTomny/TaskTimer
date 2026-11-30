"""SQLite/TaskRepository roundtrip in a totally isolated TEMP APPDATA subprocess.

No personal profile, working DB or logs are touched by this test.
"""
from __future__ import annotations
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCHEMA_TEST = r'''
import sys
sys.argv.append('--test')  # before importing tabs.logger / tabs.utils
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tabs.database import DatabaseManager
from tabs.repository import TaskRepository
from tabs.models import Task, HistoryEvent
from unified_v4.analytics_live_model import project_analytics
import os
root=Path(os.environ['APPDATA'])
database=DatabaseManager(str(root/'fixture.sqlite'))
active=Task(id='t1',client='Клиент А',task='Обновление',
    deadline=datetime(2026,12,1,12),status='Ожидание',
    completed_dates=['15.10.2026'],
    history=[HistoryEvent(datetime(2026,11,6,12),'Этап завершен [Затрачено: 1ч 30м]')])
closed=Task(id='t2',client='Клиент Б',task='Разовая работа',
    deadline=datetime(2026,11,3,10),status='Завершено',
    time_spent=420,history=[HistoryEvent(datetime(2026,11,7,18),'Задача завершена и отправлена в архив')])
deleted=Task(id='t3',client='Клиент В',task='Удалённая',
    deadline=datetime(2026,11,8,10),deleted=True,
    history=[HistoryEvent(datetime(2026,11,7,10),'Этап завершен [Затрачено: 9ч 0м]')])
for entry in (active,closed,deleted): database.upsert_task(entry)
repo=TaskRepository(database)
assert [x.id for x in repo.get_all()] == ['t1']
assert {x.id for x in repo.get_archive()} == {'t1','t2'}
result=project_analytics(repo.get_all(),repo.get_archive(),period=7,
    now=datetime(2026,11,8,13,0,tzinfo=timezone(timedelta(hours=3))),
    local_tz=timezone(timedelta(hours=3)))
assert (result.distinct_tasks,result.total_minutes,result.completed,result.closed)==(2,90,2,1)
assert result.undated_seconds == 420
assert result.clients == (('Клиент А',90),)
print('PASS: isolated real SQLite schema roundtrip')
'''


class RealSchemaContract(unittest.TestCase):
    def test_archive_overlaps_active_without_inflating_totals(self):
        with tempfile.TemporaryDirectory(prefix='v4_analytics_appdata_') as directory:
            env = os.environ.copy()
            env['APPDATA'] = directory
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            completed = subprocess.run(
                [sys.executable, '-B', '-c', SCHEMA_TEST], cwd=str(ROOT),
                env=env, capture_output=True, text=True, timeout=40,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + '\n' + completed.stderr)
            self.assertIn('PASS: isolated real SQLite schema roundtrip', completed.stdout)

if __name__ == '__main__': unittest.main()
