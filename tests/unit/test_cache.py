"""Cache test suite: cache hit/miss behavior."""

from __future__ import annotations

import pytest

from sunrise_sunset_calendar import cache, clock, year
from sunrise_sunset_calendar.place import Place

PLACE = Place(40.0, 15.0)


@pytest.fixture(autouse=True)
def fresh_cache() -> None:
    cache.reset()


def test_year_profile_is_cached_per_utc_offset() -> None:
    profile = year.year_profile(PLACE, 2026, 1.0)
    assert len(profile) == 365
    assert year.year_profile(PLACE, 2026, 1.0) == profile
    assert year.year_profile(PLACE, 2026, 1.0) is profile
    assert year.year_profile(PLACE, 2026, 2.0) != profile


def test_solar_calc_cache_hit() -> None:
    store = cache.get().solar_calc

    key = "2026-02-15:40.0000:15.0000:1.00"
    data = {"test": "data"}

    store[key] = data
    result = cache.get().solar_calc.get(key)

    assert result == data


def test_solar_calc_cache_miss() -> None:
    result = cache.get().solar_calc.get("nonexistent-key")
    assert result is None


def test_week_summary_is_cached() -> None:
    week_start = clock.local_timestamp(2026, 2, 1, 0, 0, 0)

    summary = year.week_summary(week_start, PLACE, 1.0)

    assert year.week_summary(week_start, PLACE, 1.0) == summary
    assert year.week_summary(week_start, PLACE, 1.0) is summary
    assert summary["end_length"] > summary["start_length"], "Days lengthen in February"
    assert summary["trend"] == "increasing"
