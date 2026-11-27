"""Pure in-memory demonstration of a date range; no export or I/O."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class PreviewRange:
    start: date
    end: date

    @property
    def valid(self) -> bool:
        return self.start <= self.end

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1 if self.valid else 0

    @property
    def caption(self) -> str:
        return f"{self.start:%d.%m.%Y} — {self.end:%d.%m.%Y}"

    @property
    def export_values(self) -> tuple[str, str]:
        """Match the existing DateRangeDialog.get_dates format; never export."""
        return (self.start.isoformat(), self.end.isoformat())


def recent_month(today: date) -> PreviewRange:
    """Mirror QDate.addMonths(-1) including end-of-month clamp, in pure Python."""
    month = today.month - 1 or 12
    year = today.year if today.month != 1 else today.year - 1
    from calendar import monthrange
    return PreviewRange(date(year, month, min(today.day, monthrange(year, month)[1])), today)
