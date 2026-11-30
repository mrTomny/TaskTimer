"""Domain math for real analytics. No Qt and no user's database required."""
from __future__ import annotations
import unittest
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from unified_v4.analytics_live_model import project_analytics, _spent_seconds

TZ = timezone(timedelta(hours=3))


def hist(day, action):
    return SimpleNamespace(timestamp=datetime.combine(day, datetime.min.time()).replace(hour=12), action=action)


def task(id='A', status='Ожидание', *, deadline=None, history=(), time_spent=0,
         active_since='', client='Клиент', completed_dates=(), deleted=False):
    return SimpleNamespace(id=id, status=status,
        deadline=deadline or datetime(2026, 11, 12, 9), history=list(history),
        time_spent=time_spent, active_since=active_since, client=client,
        completed_dates=list(completed_dates), deleted=deleted)

NOW = datetime(2026, 11, 8, 14, 0, tzinfo=TZ)


def data(active=(), archive=(), *, period=7, now=NOW, local_tz=TZ, tz_offset=3):
    return project_analytics(active, archive, period=period, now=now,
                             local_tz=local_tz, tz_offset=tz_offset)


class AnalyticsMathTests(unittest.TestCase):
    def test_deduplicates_active_task_also_in_archive(self):
        t = task(completed_dates=('01.11.2026',), history=[hist(date(2026,11,7),'Этап завершен [Затрачено: 1ч 20м]')])
        report = data([t], [t])
        self.assertEqual(report.distinct_tasks, 1)
        self.assertEqual(report.total_minutes, 80)
        self.assertEqual(report.completed, 1)
        self.assertEqual(report.distribution['waiting'], 1)

    def test_deletion_ignored(self):
        t = task(deleted=True, history=[hist(date(2026,11,8), 'Этап завершен [Затрачено: 20м]')])
        self.assertEqual(data([t]).total_minutes, 0)
        self.assertEqual(data([t]).distinct_tasks, 0)

    def test_history_minutes_only_at_actual_event_date(self):
        t = task(completed_dates=('28.10.2026',), history=[hist(date(2026,11,7), 'Этап завершен [Затрачено: 2ч 30м]')])
        result = data([t])
        self.assertEqual(result.daily[-2].minutes, 150)
        self.assertEqual(result.daily[-1].minutes, 0)
        self.assertEqual(result.completed, 1)

    def test_cumulative_unstamped_time_not_fabricated_today(self):
        result = data([task(time_spent=7200)])
        self.assertEqual(result.total_minutes, 0)
        self.assertEqual(result.undated_seconds, 7200)

    def test_running_session_allocated_across_midnight(self):
        t = task(status='В работе', active_since='2026-11-07 23:30:00', time_spent=600)
        result = data([t], now=datetime(2026,11,8,0,30,tzinfo=TZ))
        self.assertEqual(result.daily[-2].minutes, 30)
        self.assertEqual(result.daily[-1].minutes, 30)
        self.assertEqual(result.total_minutes, 60)
        self.assertEqual(result.undated_seconds, 600)

    def test_idle_task_active_since_ignored(self):
        t = task(status='Ожидание', active_since='2026-11-08 01:00:00')
        self.assertEqual(data([t]).total_minutes, 0)

    def test_work_started_in_future_ignored(self):
        t = task(status='В работе', active_since='2026-11-09 09:00:00')
        self.assertEqual(data([t]).total_minutes, 0)

    def test_work_90_days_start_is_capped(self):
        t = task(status='В работе', active_since='2026-01-01 00:00:00')
        result = data([t], period=7)
        self.assertEqual(result.total_minutes, 7 * 24 * 60 - 10 * 60)

    def test_completion_and_cancel_have_distinct_semantics(self):
        t1 = task('stage', history=[hist(date(2026,11,8),'Этап завершен [Затрачено: 40м]')])
        t2 = task('done', status='Завершено', history=[hist(date(2026,11,8), 'Задача завершена и отправлена в архив')])
        t3 = task('cancel', status='Завершено', history=[hist(date(2026,11,8), 'Задача отменена и отправлена в архив')])
        result = data([t1],[t2,t3])
        self.assertEqual(result.completed, 2)
        self.assertEqual(result.closed, 2)
        self.assertEqual(result.distribution['done'], 2)
        self.assertEqual(result.total_minutes, 40)

    def test_no_created_dates_are_invented(self):
        result = data([task(history=[hist(date(2026,11,8),'Задача создана')])])
        self.assertEqual(sum(x.created for x in result.daily), 0)

    def test_sessions_use_real_start_history(self):
        t = task(history=[hist(date(2026,11,8), 'Взято в работу. Дедлайн изменен'),hist(date(2026,11,8), 'Взято в работу. Дедлайн изменен')])
        self.assertEqual(data([t]).sessions, 2)

    def test_unique_clients_grouped_by_seconds(self):
        a = task('A', client='А', history=[hist(date(2026,11,8),'Этап завершен [Затрачено: 1ч 15м]')])
        b = task('B', client='Б', history=[hist(date(2026,11,8),'Этап завершен [Затрачено: 2ч 0м]')])
        self.assertEqual(data([a,b]).clients, (('Б',120),('А',75)))

    def test_status_waiting_overdue_working_done(self):
        a = task('waiting', deadline=datetime(2026,11,9,12))
        b = task('overdue', deadline=datetime(2026,11,1,12))
        c = task('working', status='В работе', deadline=datetime(2026,11,1,12))
        d = task('done', status='Завершено')
        self.assertEqual(data([a,b,c],[d]).distribution, {'done':1,'active':1,'waiting':1,'overdue':1})

    def test_app_timezone_affects_event_day(self):
        # A naive 23:30 on a UTC PC corresponds to 02:30 next day in UTC+3.
        local_utc = timezone.utc
        t = task(history=[hist(date(2026,11,7), 'Этап завершен [Затрачено: 15м]')])
        t.history[0].timestamp = datetime(2026,11,7,23,30)
        result = data([t], local_tz=local_utc)
        self.assertEqual(result.daily[-1].minutes, 15)

    def test_saved_deadline_is_app_timezone_not_pc(self):
        t = task(deadline=datetime(2026,11,8,12))
        self.assertEqual(data([t],local_tz=timezone.utc).distribution['overdue'], 1)

    def test_non_current_period_data_excluded(self):
        t=task(history=[hist(date(2026,10,8),'Этап завершен [Затрачено: 65м]')])
        self.assertEqual(data([t], period=7).total_minutes, 0)
        self.assertEqual(data([t], period=90).total_minutes, 65)

    def test_all_periods_cover_exact_dates(self):
        for period in (7,30,90):
            with self.subTest(period=period):
                report=data(period=period)
                self.assertEqual(len(report.daily),period)
                self.assertEqual(report.daily[-1].day,NOW.date())
                self.assertEqual(report.daily[0].day, NOW.date()-timedelta(days=period-1))

    def test_empty_not_fake_counts(self):
        report=data()
        self.assertEqual((report.total_minutes,report.completed,report.closed,report.active_days,report.sessions,report.distinct_tasks),(0,0,0,0,0,0))
        self.assertEqual(report.peak_day,None)

    def test_event_has_seconds_no_mins_fabricated(self):
        self.assertEqual(_spent_seconds('Затрачено: 1ч 20м'),4800)
        self.assertEqual(_spent_seconds('Перенос [Затрачено: 2м]'),120)
        self.assertEqual(_spent_seconds('Без времени'),0)
        self.assertEqual(_spent_seconds('Затрачено: непонятно'),0)

    def test_bad_values_never_negative(self):
        t=task(time_spent=-5, status='В работе', active_since='not valid')
        self.assertEqual(data([t]).undated_seconds,0)
        self.assertEqual(data([t]).total_minutes,0)

    def test_invalid_period_and_time(self):
        with self.assertRaises(ValueError):data(period=31)
        with self.assertRaises(ValueError):data(now=datetime(2026,11,8,12))

if __name__=='__main__':unittest.main()

class ClientRoundingTests(unittest.TestCase):
    def test_minutes_reconcile_between_clients_and_daily_chart(self):
        t1 = task('a', client='А', status='В работе', active_since='2026-11-08 13:59:20')
        t2 = task('b', client='Б', status='В работе', active_since='2026-11-08 13:59:20')
        result = data([t1, t2])
        self.assertEqual(result.total_minutes, 1)
        self.assertEqual(sum(value for _, value in result.clients), 1)
