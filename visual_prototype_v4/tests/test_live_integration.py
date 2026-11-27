"""Pure-model regression checks; Qt/Windows integration remains a manual test."""
import ast
import importlib.util
from pathlib import Path
from datetime import datetime, timedelta
from types import SimpleNamespace
import unittest

HERE=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('v4_live_adapter',HERE/'live_adapter.py')
module=importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name]=module
spec.loader.exec_module(module)


class AdapterTests(unittest.TestCase):
    def task(self, **kw):
        d=dict(id='abc',task='Проверка',client='Системы',
               deadline=datetime(2026,11,3,16,45),agreed_deadline=None,
               time_spent=3661,active_since='',status='В работе',
               subtasks=[{'text':'Первый','completed':True},{'text':'Второй','completed':False}],
               history=[],notes='')
        d.update(kw)
        return SimpleNamespace(**d)

    def test_real_subtask_progress(self):
        v=module.view_task(self.task(),datetime(2026,11,3,13))
        self.assertEqual(v.percent,50)
        self.assertEqual(v.elapsed,'01:01:01')
        self.assertEqual(v.planned,'')

    def test_no_fabricated_progress(self):
        v=module.view_task(self.task(subtasks=[]),datetime(2026,11,3,13))
        self.assertIsNone(v.percent)

    def test_active_elapsed_uses_existing_start(self):
        v=module.view_task(self.task(time_spent=60,active_since='2026-11-03 12:58:00'),datetime(2026,11,3,13))
        self.assertEqual(v.elapsed,'00:03:00')

    def test_overdue_maps_to_visual_state(self):
        v=module.view_task(self.task(status='Ожидание',deadline=datetime(2026,11,2,12)),datetime(2026,11,3,13))
        self.assertEqual(v.state,'Просрочено')

    def test_operating_deadline_matches_scheduler(self):
        v=module.view_task(self.task(agreed_deadline=datetime(2026,11,7,9)),datetime(2026,11,3,13))
        self.assertEqual(v.deadline,'03.11.2026 16:45')

    def test_correct_today(self):
        v=module.view_task(self.task(),datetime(2026,11,3,13))
        self.assertTrue(v.is_today)

    def test_long_hours(self):
        self.assertEqual(module.hms(100*3600+59),'100:00:59')

    def test_invalid_active_since_is_safe(self):
        self.assertEqual(module.spent_seconds(self.task(active_since='bad')),3661)

    def test_history_is_reverse_order(self):
        h=[SimpleNamespace(timestamp=datetime(2026,11,2,12,1),action='Первое'),
           SimpleNamespace(timestamp=datetime(2026,11,2,13,2),action='Второе')]
        self.assertEqual(module.history_rows(self.task(history=h)),[('13:02','Второе'),('12:01','Первое')])

    def test_screenshot_only_from_actual_marker(self):
        t=self.task(notes='<p>[Скриншот-отчет: C:\\TMP\\one.png]</p>')
        self.assertEqual(module.screenshot_paths(t),['C:\\TMP\\one.png'])
        self.assertEqual(module.screenshot_paths(self.task()),[])

    def test_no_directory_io_for_nonexistent(self):
        self.assertEqual(module.file_info('C:\\fake\\missing.png')[1],'Файл недоступен')

    def test_all_modules_parse(self):
        for name in ('panels.py','live_integration.py','live_adapter.py'):
            with self.subTest(name=name):
                ast.parse((HERE/name).read_text(encoding='utf-8'))

    def test_approved_visual_demo_is_still_supported(self):
        s=(HERE/'panels.py').read_text(encoding='utf-8')
        self.assertIn('self.live_mode=False',s)
        self.assertIn('VISUAL DEMO',s)
        self.assertIn('TEST MODE',s)

    def test_no_second_timer_or_db_access(self):
        s=(HERE/'live_integration.py').read_text(encoding='utf-8')
        self.assertNotIn('TaskService.start_timer(',s)
        self.assertNotIn('DatabaseManager(',s)
        self.assertNotIn('sqlite3.connect(',s)
        self.assertIn('events.action_update_task_notes.emit(',s)
        self.assertIn('events.action_update_subtasks.emit(',s)

    def test_launcher_enforces_sandbox_before_app_import(self):
        s=(HERE.parent/'unified_v4/launcher.py').read_text(encoding='utf-8')
        self.assertLess(s.index('ensure_profile_ready(spec)'),s.index('from .host import V4Host'))
        self.assertLess(s.index('profile != spec.directory.resolve()'),s.index('from .host import V4Host'))
        self.assertIn('TaskTimer-4-DEV',s)


if __name__=='__main__':unittest.main()
