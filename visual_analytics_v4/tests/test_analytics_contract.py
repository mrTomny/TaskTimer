"""Pure Python validations; PyQt6 runtime tests still mandatory for approval."""
import ast
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent))
from visual_analytics_v4.demo_data import (TODAY,DAYS,TASKS,period_days,period_metrics,task_distribution,client_distribution,format_duration,date_caption)

class AnalyticsContractTests(unittest.TestCase):
    def test_data_reproducible(self):self.assertEqual(len(DAYS),120)
    def test_sorted_daily(self):self.assertEqual([r.day for r in DAYS],sorted(r.day for r in DAYS))
    def test_frozen_date(self):self.assertEqual(TODAY.isoformat(),'2026-11-03')
    def test_period_7(self):self.assertEqual(len(period_days(7)),7)
    def test_period_30(self):self.assertEqual(len(period_days(30)),30)
    def test_period_90(self):self.assertEqual(len(period_days(90)),90)
    def test_period_end(self):self.assertEqual(period_days(7)[-1].day,TODAY)
    def test_invalid_period(self):
        with self.assertRaises(ValueError):period_days(31)
    def test_total(self):self.assertEqual(period_metrics(30)['total_minutes'],sum(x.minutes for x in period_days(30)))
    def test_active_days(self):self.assertEqual(period_metrics(30)['active_days'],sum(x.minutes>0 for x in period_days(30)))
    def test_peak(self):self.assertEqual(period_metrics(30)['peak_minutes'],max(x.minutes for x in period_days(30)))
    def test_no_negative(self):self.assertTrue(all(x.minutes>=0 and x.sessions>=0 for x in DAYS))
    def test_format(self):self.assertEqual(format_duration(95),'01:35')
    def test_format_long(self):self.assertEqual(format_duration(60*39+5),'39:05')
    def test_negative_format(self):
        with self.assertRaises(ValueError):format_duration(-1)
    def test_distribution(self):self.assertEqual(sum(task_distribution().values()),len(TASKS))
    def test_client_sums(self):self.assertEqual(sum(v for _,v in client_distribution()),sum(t.minutes for t in TASKS))
    def test_client_sorted(self):self.assertEqual(list(client_distribution()),sorted(client_distribution(),key=lambda x:(-x[1],x[0])))
    def test_date_caption(self):self.assertEqual(date_caption(TODAY),'3 ноября')
    def test_modules_compile(self):
        for file in ROOT.glob('*.py'):
            ast.parse(file.read_text(encoding='utf8'),filename=str(file))
    def test_independent_modules(self):
        for file in ROOT.glob('*.py'):
            text=file.read_text(encoding='utf8')
            tree=ast.parse(text)
            imports=[]
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):imports.extend(alias.name for alias in node.names)
                elif isinstance(node,ast.ImportFrom) and node.module:imports.append(node.module)
            for name in imports:
                self.assertFalse(name=='TaskTimer' or name.startswith(('tabs.','visual_calendar_v4','visual_prototype_v4','Classic')),f'{file}: unexpected import {name}')
    def test_screenshots_are_real_qt(self):self.assertIn('view.grab().save', (ROOT/'launcher.py').read_text(encoding='utf8'))
    def test_demo_no_filesystem_data_access(self):
        text=(ROOT/'demo_data.py').read_text(encoding='utf8')
        for unsafe in ('sqlite3','requests','open(', 'read_text(', 'read_bytes(','TaskRepository','GuildDashboard'):
            self.assertNotIn(unsafe,text)

if __name__=='__main__':unittest.main()
