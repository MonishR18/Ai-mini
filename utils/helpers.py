"""Utility helper functions for date parsing, normalization, and formatting."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional


def parse_deadline(deadline_str: str) -> datetime:
    """Parse an ISO date or datetime string into a naive local datetime.

    If only a date (YYYY-MM-DD) is provided, treat the deadline as 23:59:00
    on that date.
    """
    cleaned = deadline_str.strip()
    if len(cleaned) == 10:
        d = date.fromisoformat(cleaned)
        return datetime(d.year, d.month, d.day, 23, 59, 0)
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is not None:
        dt = dt.replace(tzinfo=None)
    return dt


def parse_optional_date(date_str: Optional[str]) -> Optional[date]:
    """Parse an optional YYYY-MM-DD date string."""
    if not date_str:
        return None
    return date.fromisoformat(date_str.strip()[:10])


def hours_until(deadline_str: str, reference_time: Optional[datetime] = None) -> float:
    """Compute signed hours remaining until the given deadline."""
    now = reference_time or datetime.now()
    target = parse_deadline(deadline_str)
    delta = target - now
    return delta.total_seconds() / 3600.0


def days_until(date_str: Optional[str], reference_date: Optional[date] = None) -> Optional[int]:
    """Compute signed days remaining until an optional date string."""
    target = parse_optional_date(date_str)
    if target is None:
        return None
    ref = reference_date or date.today()
    return (target - ref).days


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Clamp a numeric value into [low, high]."""
    return max(low, min(high, value))


def format_time_from_minutes(total_minutes: int) -> str:
    """Format minutes since midnight as HH:MM (24-hour clock)."""
    total_minutes = total_minutes % (24 * 60)
    hours = total_minutes // 60
    minutes = total_minutes % 60
    return f"{hours:02d}:{minutes:02d}"


def format_duration(hours: float) -> str:
    """Format float hours into human-readable 'Xh Ym' text."""
    total_mins = max(0, int(round(hours * 60)))
    hrs, mins = divmod(total_mins, 60)
    if hrs and mins:
        return f"{hrs}h {mins}m"
    if hrs:
        return f"{hrs}h"
    return f"{mins}m"


def get_week_bounds(reference_date: Optional[date] = None) -> tuple[date, date]:
    """Return Monday and Sunday dates for the week containing reference_date."""
    ref = reference_date or date.today()
    start = ref - timedelta(days=ref.weekday())
    end = start + timedelta(days=6)
    return start, end
