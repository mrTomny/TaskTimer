"""Integration contract; never opens a production database or Qt UI."""
import ast
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from datetime import datetime, timedelta, timezone

from unified_v4.analytics_live_access import load_test_analytics_snapshot

HERE=Path(__file__).resolve().parents[1]

class LiveAnalyticsContractTests(unittest.TestCase):
    def test_profile_verified_before_repository_read(self):
        repo=SimpleNamespace(get_all=Mock(),get_archive=Mock())
        with patch('unified_v4.analytics_live_access._assert_isolated_test_profile',side_effect=RuntimeError('blocked')):
            with self.assertRaisesRegex(RuntimeError,'blocked'):
                load_test_analytics_snapshot(SimpleNamespace(tz_offset=3),repo,7)
        repo.get_all.assert_not_called()
        repo.get_archive.assert_not_called()

    def test_verified_load_reads_both_sources_once(self):
        repo=SimpleNamespace(get_all=Mock(return_value=[]),get_archive=Mock(return_value=[]))
        with patch('unified_v4.analytics_live_access._assert_isolated_test_profile') as guard:
            snapshot=load_test_analytics_snapshot(SimpleNamespace(tz_offset=3),repo,30)
        guard.assert_called_once()
        repo.get_all.assert_called_once()
        repo.get_archive.assert_called_once()
        self.assertEqual(snapshot.distinct_tasks,0)
        self.assertEqual(snapshot.total_minutes,0)
        self.assertEqual(len(snapshot.daily),30)

    def test_embedded_uses_separate_live_subclass(self):
        text=(HERE/'workspace.py').read_text(encoding='utf-8')
        self.assertIn('from .analytics_live_integration import AnalyticsLiveV4',text)
        self.assertIn("'analytics': AnalyticsLiveV4(task_repo, main_win)",text)
        self.assertIn("self.screens['analytics'].refresh_live_data()",text)
        self.assertNotIn("'analytics': AnalyticsV4Window('compact')",text)

    def test_no_touch_to_preview_or_core(self):
        src=(HERE/'analytics_live_integration.py').read_text(encoding='utf-8')
        tree=ast.parse(src)
        self.assertIn('load_test_analytics_snapshot',src)
        self.assertNotIn('db_file.write',src)
        self.assertNotIn('sqlite3.connect',src)
        self.assertIn('super().__init__',src)
        self.assertIn('LiveHeatmapCanvas',src)
        self.assertIn('LiveClientBars',src)
        self.assertIn('LiveDonutCanvas',src)
        self.assertTrue(tree.body)

    def test_status_not_period_and_no_fake_created_counter(self):
        src=(HERE/'analytics_live_integration.py').read_text(encoding='utf-8')
        self.assertIn('report.distribution',src)
        self.assertIn('report.closed',src)
        self.assertNotIn('metrics["created"]',src)
        self.assertNotIn('demo_data.TASKS',src)

if __name__=='__main__':unittest.main()
