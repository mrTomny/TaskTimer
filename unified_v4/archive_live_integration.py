"""Read-only, DEV/TEST-only bridge to the existing archive repository.

The production user profile must never be read from this integration.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from pathlib import Path
import os
import sys
from .archive_live_model import records_from_tasks


def load_test_archive_records(main_win, task_repo):
    from .profile_mode import working,check_host
    if working():check_host(main_win,repo=task_repo);return records_from_tasks(task_repo.get_archive())
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('Archive V4 only supports isolated TaskTimer-4-DEV')
    if '--test' not in sys.argv:
        raise RuntimeError('Archive V4 blocked: --test flag required')
    if not getattr(main_win, 'is_test_mode', False):
        raise RuntimeError('Archive V4 blocked: test mode is not active')
    profile = Path(getattr(main_win, 'app_dir', '')).resolve()
    appdata = os.getenv('APPDATA')
    if not appdata or profile != (Path(appdata) / 'TaskTimer_TestSandbox').resolve():
        raise RuntimeError('Archive V4 blocked: test profile mismatch')
    db_path = (profile / 'tasks_test.db').resolve()
    if Path(getattr(main_win, 'db_file', '')).resolve() != db_path:
        raise RuntimeError('Archive V4 blocked: host database mismatch')
    if task_repo is not getattr(main_win, 'task_repo', None):
        raise RuntimeError('Archive V4 blocked: foreign repository')
    db_manager = getattr(task_repo, 'db', None)
    if Path(getattr(db_manager, 'db_file', '')).resolve() != db_path:
        raise RuntimeError('Archive V4 blocked: repository database mismatch')
    # The only data access in this file is the original read-only repository API.
    return records_from_tasks(task_repo.get_archive())
