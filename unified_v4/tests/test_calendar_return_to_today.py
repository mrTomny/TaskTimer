"""Qt-free navigation tests for embedded LIVE calendar (not standalone DEMO)."""
from __future__ import annotations

import ast
from datetime import date
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[2]
CAL_SOURCE = ROOT / 'unified_v4' / 'calendar_live_integration.py'
WORKSPACE_SOURCE = ROOT / 'unified_v4' / 'workspace.py'


class _Clock:
    value = date(2026, 11, 7)

    @classmethod
    def today(cls):
        return cls.value


class _Button:
    def __init__(self):
        self.object_name = None
        self.unpolished = 0
        self.polished = 0

    def setObjectName(self, value):
        self.object_name = value

    def style(self):
        return self

    def unpolish(self, button):
        self.unpolished += 1

    def polish(self, button):
        self.polished += 1


def _isolated_calendar_class(load):
    """Compile actual method bodies, excluding Qt import and widget setup."""
    tree = ast.parse(CAL_SOURCE.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'CalendarLiveV4')
    names = {'_restore_current_month', 'go_today', 'refresh_live_data'}
    subset = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert {n.name for n in subset} == names
    slim = ast.Module(body=[ast.ClassDef(name='CalendarLiveV4', bases=[], keywords=[], body=subset,
                                         decorator_list=[])], type_ignores=[])
    ast.fix_missing_locations(slim)
    scope = {'date': _Clock, 'time_service':SimpleNamespace(now=lambda offset:SimpleNamespace(date=lambda:_Clock.value)), 'load_test_calendar_events': load}
    exec(compile(slim, str(CAL_SOURCE), 'exec'), scope)
    return scope['CalendarLiveV4']


def _isolated_open_route():
    tree = ast.parse(WORKSPACE_SOURCE.read_text(encoding='utf-8'))
    route = next(node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == 'open_route')
    module = ast.Module(body=[route], type_ignores=[])
    ast.fix_missing_locations(module)
    scope = {}
    exec(compile(module, str(WORKSPACE_SOURCE), 'exec'), scope)
    return scope['open_route']


def _calendar(load=None):
    load = load or Mock(return_value=[SimpleNamespace(id='real-task')])
    cls = _isolated_calendar_class(load)
    cal = cls()
    cal._live_ready = True
    cal.mode = 'Неделя'
    cal.month = date(2025, 3, 1)
    cal.selected = date(2025, 3, 20)
    cal.live_events = ('old',)
    cal.search = SimpleNamespace(text=Mock(return_value='клиент'))
    cal.state = 'active'
    cal.mode_buttons = {key: _Button() for key in ('Месяц', 'Неделя', 'День')}
    cal._render = Mock()
    cal._main_win = object()
    cal._task_repo = object()
    return cal, load


class TodayNavigationTests(unittest.TestCase):
    def setUp(self):
        _Clock.value = date(2026, 11, 7)

    def test_today_button_resets_month_selection_and_view(self):
        cal, _ = _calendar()
        cal.go_today()
        self.assertEqual(cal.month, date(2026, 11, 7))
        self.assertEqual(cal.selected, date(2026, 11, 7))
        self.assertEqual(cal.mode, 'Месяц')
        self.assertEqual(cal.mode_buttons['Месяц'].object_name, 'tabOn')
        self.assertEqual(cal.mode_buttons['Неделя'].object_name, 'tabOff')
        cal._render.assert_called_once_with()

    def test_return_to_calendar_resets_after_paging(self):
        cal, load = _calendar()
        cal.refresh_live_data(return_to_today=True)
        self.assertEqual(cal.selected, _Clock.value)
        self.assertEqual(cal.month, _Clock.value)
        self.assertEqual(cal.mode, 'Месяц')
        self.assertEqual(tuple(e.id for e in cal.live_events), ('real-task',))
        load.assert_called_once_with(cal._main_win, cal._task_repo)
        cal._render.assert_called_once_with()

    def test_event_refresh_does_not_jump_to_today(self):
        cal, _ = _calendar()
        cal.refresh_live_data()
        self.assertEqual(cal.selected, date(2025, 3, 20))
        self.assertEqual(cal.mode, 'Неделя')
        cal._render.assert_called_once_with()

    def test_failed_repository_read_does_not_reset_position_or_records(self):
        cal, _ = _calendar(Mock(side_effect=RuntimeError('profile blocked')))
        with self.assertRaisesRegex(RuntimeError, 'profile blocked'):
            cal.refresh_live_data(return_to_today=True)
        self.assertEqual(cal.selected, date(2025, 3, 20))
        self.assertEqual(cal.live_events, ('old',))
        cal._render.assert_not_called()

    def test_today_is_computed_on_each_entry_even_across_midnight(self):
        cal, _ = _calendar()
        cal.go_today()
        _Clock.value = date(2026, 12, 1)
        cal.refresh_live_data(return_to_today=True)
        self.assertEqual(cal.selected, date(2026, 12, 1))
        self.assertEqual(cal.month, date(2026, 12, 1))

    def test_search_and_status_filter_remain_unchanged(self):
        cal, _ = _calendar()
        search = cal.search
        cal.refresh_live_data(return_to_today=True)
        self.assertIs(cal.search, search)
        self.assertEqual(cal.state, 'active')

    def test_no_mode_button_restyle_if_already_month(self):
        cal, _ = _calendar()
        cal.mode = 'Месяц'
        cal.go_today()
        self.assertTrue(all(b.unpolished == 0 for b in cal.mode_buttons.values()))
        cal._render.assert_called_once_with()

    def test_route_reentry_requests_date_reset_and_only_embedded_view_changes(self):
        workspace = WORKSPACE_SOURCE.read_text(encoding='utf-8')
        self.assertIn("self.screens['calendar'].refresh_live_data(return_to_today=True)", workspace)
        self.assertIn("self.refresh_live_data()", CAL_SOURCE.read_text(encoding='utf-8'))
        preview = (ROOT / 'visual_calendar_v4' / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.selected=DEMO_TODAY;self.month=DEMO_TODAY', preview)

    def test_workspace_reentry_calls_live_calendar_reset(self):
        route = _isolated_open_route()
        calendar = Mock()
        home = Mock()
        host = SimpleNamespace(screens={'home': home, 'calendar': calendar},
                               _route='home', stack=Mock(), _update_selected_rail=Mock())
        route(host, 'calendar')
        home.flush_notes.assert_called_once_with()
        calendar.refresh_live_data.assert_called_once_with(return_to_today=True)
        host.stack.setCurrentWidget.assert_called_once_with(calendar)
        self.assertEqual(host._route, 'calendar')

    def test_reselecting_calendar_also_returns_to_today(self):
        route = _isolated_open_route()
        calendar = Mock()
        host = SimpleNamespace(screens={'calendar': calendar},
                               _route='calendar', stack=Mock(), _update_selected_rail=Mock())
        route(host, 'calendar')
        calendar.refresh_live_data.assert_called_once_with(return_to_today=True)

    def test_navigation_change_is_only_date_and_mode(self):
        cal, _ = _calendar()
        original_repo = cal._task_repo
        original_host = cal._main_win
        cal.refresh_live_data(return_to_today=True)
        self.assertIs(cal._task_repo, original_repo)
        self.assertIs(cal._main_win, original_host)


if __name__ == '__main__':
    unittest.main()
