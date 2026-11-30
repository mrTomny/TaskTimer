#analytics.py

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import calendar
import re

from tabs.utils import calculate_dynamic_time


@dataclass
class AnalyticsData:
    total_tasks: int
    completed_tasks: int
    completed_this_month: int
    progress: int
    daily_minutes: dict
    year: int
    month: int
    today: int


class AnalyticsService:
    def __init__(self, task_repo):
        self.task_repo = task_repo

    def collect(self, tz_offset=3):
        rows = self.task_repo.get_all() + self.task_repo.get_archive()
        all_tasks = list({task.id: task for task in rows}.values())
        total_tasks = len(all_tasks)
        completed_tasks = sum(
            1 for task in all_tasks
            if getattr(task, "status", "") == "Завершено"
        )

        current_tz = timezone(timedelta(hours=tz_offset))
        now = datetime.now(current_tz)
        curr_month_str = now.strftime("%m.%Y")

        completed_this_month = 0
        days_in_month = calendar.monthrange(now.year, now.month)[1]
        daily_minutes = {day: 0 for day in range(1, days_in_month + 1)}

        for task in all_tasks:
            for history in getattr(task, "history", []):
                log_text = history.action if hasattr(history, "action") else str(history)

                if any(word in log_text.lower() for word in ["успешн", "завершен", "выполнен"]):
                    if hasattr(history, "timestamp") and isinstance(history.timestamp, datetime):
                        if history.timestamp.strftime("%m.%Y") == curr_month_str:
                            completed_this_month += 1

                if "Затрачено:" in log_text:
                    match_time = re.search(r"Затрачено:\s*([\dчм\s]+)", log_text)
                    if match_time:
                        time_text = match_time.group(1).strip()
                        minutes = 0

                        hour_match = re.search(r"(\d+)\s*ч", time_text)
                        minute_match = re.search(r"(\d+)\s*м", time_text)

                        if hour_match:
                            minutes += int(hour_match.group(1)) * 60
                        if minute_match:
                            minutes += int(minute_match.group(1))

                        if hasattr(history, "timestamp") and isinstance(history.timestamp, datetime):
                            if history.timestamp.strftime("%m.%Y") == curr_month_str:
                                daily_minutes[history.timestamp.day] += minutes
                        else:
                            match_date = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", log_text)
                            if match_date and f"{match_date.group(2)}.{match_date.group(3)}" == curr_month_str:
                                daily_minutes[int(match_date.group(1))] += minutes

            if getattr(task, "time_spent", 0) > 0:
                total_spent, _ = calculate_dynamic_time(task, tz_offset)
                daily_minutes[now.day] += total_spent // 60

        progress = int((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

        return AnalyticsData(
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            completed_this_month=completed_this_month,
            progress=progress,
            daily_minutes=daily_minutes,
            year=now.year,
            month=now.month,
            today=now.day,
        )