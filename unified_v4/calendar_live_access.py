"""Pure TEST profile gate for Calendar V4; no Qt imports or writes."""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
import os
import sys
from pathlib import Path
from .calendar_live_model import project_calendar_tasks


def _assert_isolated_test_profile(main_win, task_repo):
    from .profile_mode import working,check_host
    if working():check_host(main_win,repo=task_repo);return
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('Calendar V4 blocked outside isolated TaskTimer-4-DEV')
    if '--test' not in sys.argv or not getattr(main_win, 'is_test_mode', False):
        raise RuntimeError('Calendar V4 requires active --test mode')
    appdata = os.getenv('APPDATA')
    if not appdata:
        raise RuntimeError('Calendar V4 cannot verify APPDATA')
    profile = (Path(appdata) / 'TaskTimer_TestSandbox').resolve()
    if Path(getattr(main_win, 'app_dir', '')).resolve() != profile:
        raise RuntimeError('Calendar V4 blocked: unexpected profile')
    database = (profile / 'tasks_test.db').resolve()
    if Path(getattr(main_win, 'db_file', '')).resolve() != database:
        raise RuntimeError('Calendar V4 blocked: host database differs')
    if task_repo is not getattr(main_win, 'task_repo', None):
        raise RuntimeError('Calendar V4 blocked: foreign repository')
    if Path(getattr(getattr(task_repo, 'db', None), 'db_file', '')).resolve() != database:
        raise RuntimeError('Calendar V4 blocked: repository database differs')


def load_test_calendar_events(main_win, task_repo):
    _assert_isolated_test_profile(main_win, task_repo)
    # These APIs already exist; no new DatabaseManager/TaskRepository instances.
    return project_calendar_tasks(task_repo.get_all(), task_repo.get_archive(),tz_offset=getattr(main_win,'tz_offset',3))

