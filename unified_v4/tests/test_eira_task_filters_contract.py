"""Chrona branding, local-persona safety and week-filter regression tests (no Qt)."""
from __future__ import annotations

import ast
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import TestCase, mock
import sys

ROOT = Path(__file__).resolve().parents[2]
PANEL = (ROOT/'visual_prototype_v4/panels.py').read_text(encoding='utf-8')
PAINTER = (ROOT/'visual_prototype_v4/paintkit.py').read_text(encoding='utf-8')
LIVE = (ROOT/'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')
PERSONA = (ROOT/'mini_players_v4/athena_chat_runtime.py').read_text(encoding='utf-8')


def predicate():
    tree = ast.parse(PANEL)
    side = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name=='TaskSidebar')
    func = next(node for node in side.body if isinstance(node, ast.FunctionDef) and node.name=='_matches_period')
    code = compile(ast.Module(body=[func], type_ignores=[]), 'panels-filter-only', 'exec')
    namespace = {}
    exec(code, namespace)
    return namespace['_matches_period']


class EiraFilters(TestCase):
    def test_renamed_actions_and_filtered_counter(self):
        self.assertIn("self.filter='Неделя'", PANEL)
        self.assertIn("filters=[('Неделя',", PANEL)
        self.assertIn("count=str(len(self.indices))", PANEL)
        self.assertNotIn("('Активные',", PANEL)

    def test_gear_replaces_sun_ray_icon(self):
        self.assertIn("elif name=='settings':", PAINTER)
        self.assertIn('p.drawPolygon(QPolygonF(points))', PAINTER)
        self.assertIn('p.drawEllipse(QRectF(7,7,6,6))', PAINTER)

    def test_persona_retains_legacy_history_role(self):
        self.assertIn('Ты Хрона (Chrona)', PERSONA)
        self.assertIn("x.get('role') in ('user', 'athena')", PERSONA)
        self.assertIn("name = 'Пользователь' if entry['role'] == 'user' else 'Хрона'", PERSONA)

    def test_clock_and_timezone_refresh(self):
        self.assertIn('self.sidebar.tz_offset=self.main_win.tz_offset', LIVE)
        self.assertIn('current_day != previous_day', LIVE)

    def test_monday_sunday_and_overdue(self):
        matches = predicate()
        fake_tabs = ModuleType('tabs')
        fake_time = ModuleType('tabs.time_service')
        fake_time.now = lambda offset: datetime(2026, 11, 19, 12, 0)  # Thursday
        fake_tabs.time_service = fake_time
        with mock.patch.dict(sys.modules, {'tabs':fake_tabs,'tabs.time_service':fake_time}):
            owner = SimpleNamespace(filter='Неделя',live_mode=True,tz_offset=3)
            def task(when, state='Ожидает'):
                return SimpleNamespace(deadline=when,state=state)
            self.assertTrue(matches(owner,task('16.11.2026 08:00'),0))
            self.assertTrue(matches(owner,task('22.11.2026 23:59'),0))
            self.assertFalse(matches(owner,task('23.11.2026 00:01'),0))
            self.assertTrue(matches(owner,task('09.11.2026 08:00','Просрочено'),0))
            self.assertTrue(matches(owner,task('09.11.2026 08:00','В работе'),0))
            self.assertFalse(matches(owner,task('09.11.2026 08:00','Готово'),0))
            owner.filter='Сегодня'
            self.assertTrue(matches(owner,task('19.11.2026 17:00'),0))
            self.assertFalse(matches(owner,task('18.11.2026 17:00'),0))
            owner.filter='Все'
            self.assertTrue(matches(owner,task('—'),0))
