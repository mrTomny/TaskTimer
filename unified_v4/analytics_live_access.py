"""TEST-only read boundary for V4 analytics. Never creates/edits a database."""
from __future__ import annotations
from datetime import datetime
from .calendar_live_access import _assert_isolated_test_profile
from .analytics_live_model import project_analytics
from tabs.time_service import get_timezone


def load_test_analytics_snapshot(main_win, task_repo, period: int):
    # Verify every profile/repository binding BEFORE any read, including
    # fresh refreshes triggered by the Qt event bus or period buttons.
    _assert_isolated_test_profile(main_win, task_repo)
    tz = getattr(main_win, 'tz_offset', 3)
    return project_analytics(
        task_repo.get_all(), task_repo.get_archive(), period=period,
        tz_offset=tz, now=datetime.now(get_timezone(tz)),
    )
