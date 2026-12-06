"""Time-range presets for the simulation page."""
from __future__ import annotations

from datetime import date, timedelta

PRESETS: dict[str, int | None] = {
    '1 month': 30,
    '3 months': 91,
    '6 months': 182,
    'Year to date': None,        # computed
    '1 year': 365,
    '2 years': 730,
    '3 years': 1095,
    '5 years': 1826,
    'Custom': None,
}
DEFAULT_PRESET = '1 year'
EARLIEST_START = date(2005, 1, 1)


def resolve_range(preset: str, today: date | None = None,
                  custom: tuple[date, date] | None = None) -> tuple[date, date]:
    """Return (start, end) for a preset label, or the validated custom pair."""
    today = today or date.today()
    if preset == 'Custom':
        if not custom or len(custom) != 2:
            raise ValueError('Choose both a start and an end date.')
        start, end = custom
        return start, end
    if preset == 'Year to date':
        return date(today.year, 1, 1), today
    days = PRESETS.get(preset)
    if days is None:
        raise ValueError(f'Unknown time range: {preset!r}')
    return today - timedelta(days=days), today


def history_start(start: date, lookback_days: int) -> date:
    """Earliest date to download so the first rebalance has a full lookback window.

    ``lookback_days`` are trading days; ×1.5 converts to calendar days, plus a buffer
    for holidays so the estimation window is complete.
    """
    return max(EARLIEST_START, start - timedelta(days=int(lookback_days * 1.5) + 20))
