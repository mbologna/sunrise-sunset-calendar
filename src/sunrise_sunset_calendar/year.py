"""A place's year: every day's sun, the year's extremes and polar periods, its days of change, and week summaries."""

from __future__ import annotations

import calendar
from collections.abc import Callable

from . import cache
from .astronomy import calculate_equinox_solstice, calculate_sun_times
from .clock import (
    ISO_DATE,
    current_zone,
    days_later,
    format_local_time,
    local,
    local_timestamp,
    utc_timestamp,
)
from .numbers import round_int
from .place import Place


def year_profile(place: Place, year: int, utc_offset: float) -> list[dict]:
    """Solar calculations for every day of a year at one fixed UTC offset.

    Each day also has its local noon ("timestamp") and the instant its fractions count from ("midnight").
    """
    lat, lon = place.lat, place.lon
    key = f"{lat:.4f}:{lon:.4f}:{place.elev}:{year}:{utc_offset:.2f}"
    store = cache.get().year_profile
    if key not in store:
        profile = []
        days_in_year = 366 if calendar.isleap(year) else 365
        for day in range(1, days_in_year + 1):
            timestamp = local_timestamp(year, 1, day, 12, 0, 0)
            y, m, d = _local_parts(timestamp)
            midnight = utc_timestamp(y, m, d, 0, 0, 0) - round_int(utc_offset * 3600)
            profile.append(
                {"timestamp": timestamp, "midnight": midnight}
                | calculate_sun_times(y, m, d, lat, lon, utc_offset, place.horizon)
            )
        store[key] = profile
    return store[key]


def _local_parts(timestamp: int) -> tuple[int, int, int]:
    lt = local(timestamp)
    return lt.year, lt.month, lt.day


def week_summary(week_start: int, place: Place, utc_offset: float) -> dict:
    """Daylight over the seven days from week_start: first and last lengths, change and trend."""
    lat, lon = place.lat, place.lon
    key = f"{week_start}:{lat:.4f}:{lon:.4f}:{place.elev}:{utc_offset:.2f}"
    store = cache.get().week_summary
    if key in store:
        return store[key]

    lengths = []
    for i in range(7):
        parts = _local_parts(days_later(week_start, i))
        result = calculate_sun_times(*parts, lat, lon, utc_offset, place.horizon)
        lengths.append(result["daylength_h"] * 3600)

    total = lengths[-1] - lengths[0]
    trend = "increasing" if total > 300 else ("decreasing" if total < -300 else "stable")
    summary = {"start_length": lengths[0], "end_length": lengths[-1], "total_change": total, "trend": trend}
    store[key] = summary
    return summary


def day_runs(flags: list[bool], timestamps: list[int]) -> list[list[int]]:
    """Runs of consecutive true flags; a run spanning New Year stays whole."""
    n = len(flags)
    if True not in flags:
        return []
    if False not in flags:
        return [[timestamps[0], timestamps[n - 1]]]

    # Start scanning just after a false day, so no run is cut at the year boundary
    offset = flags.index(False) + 1
    runs = []
    run_start = None
    for i in range(n + 1):
        idx = (offset + i) % n
        if i < n and flags[idx]:
            if run_start is None:
                run_start = idx
        elif run_start is not None:
            runs.append([timestamps[run_start], timestamps[(idx - 1 + n) % n]])
            run_start = None
    runs.sort(key=lambda r: r[0])
    return runs


def _sunlit_all_date(day: dict) -> bool:
    """Whether a day's one sunrise or sunset falls on another date, leaving the sun up all its date.

    A solar day runs from solar midnight to solar midnight, so the first sunset after the
    midnight sun can come after local midnight: the calendar date before it has no sunset.
    """
    rise, set_ = day["sunrise_frac"], day["sunset_frac"]
    if (rise is None) == (set_ is None):
        return False
    instant = day["midnight"] + round_int((set_ if rise is None else rise) * 86400)
    return format_local_time(instant, ISO_DATE) != format_local_time(day["timestamp"], ISO_DATE)


def year_summary(place: Place, year: int, utc_offset: float) -> dict:
    """Facts about a location's year, derived from its year profile."""
    memo = cache.get().year_summary
    lat, lon = place.lat, place.lon
    key = f"{lat:.4f}:{lon:.4f}:{place.elev}:{year}:{utc_offset:.2f}:{current_zone()}"
    if key in memo:
        return memo[key]

    days = year_profile(place, year, utc_offset)
    timestamps = [d["timestamp"] for d in days]
    lengths = [d["daylength_h"] for d in days]

    def pick(values: list[float], choose: Callable[[list[float]], float]) -> list[float]:
        i = values.index(choose(values))
        return [values[i], timestamps[i]]

    polar_day = [d["polar"] == "day" or _sunlit_all_date(d) for d in days]
    polar_night = [d["polar"] == "night" for d in days]
    # No astronomical night: the sun never crosses -18° because it stays above it at midnight
    white_nights = [d["astro_begin_frac"] is None and abs(lat + d["declination_deg"]) - 90 > -18 for d in days]

    # Night lengths by day, sunset to the next sunrise, with the solar-noon stand-in for days the sun
    # doesn't rise (polar night). December's last night borrows January 1 for its morning.
    nights: list[int | None] = []
    count = len(days)
    for i, d in enumerate(days):
        j = (i + 1) % count
        start = d["sunset_frac"]
        if start is None:
            start = d["solar_noon_frac"] if polar_night[i] else None
        end = days[j]["sunrise_frac"]
        if end is None:
            end = days[j]["solar_noon_frac"] if polar_night[j] else None
        if start is None or end is None:
            nights.append(None)
        elif d["sunset_frac"] is None and days[j]["sunrise_frac"] is None:
            nights.append(86400)  # around the clock, solar noon to solar noon: 24 hours, as periods.span_length()
        else:
            nights.append(round_int((end + 1 - start) * 86400))

    polar = True in polar_day or True in polar_night
    result = {
        "days": days,
        "polar": polar,
        "daylight_min": pick(lengths, min),
        "daylight_max": pick(lengths, max),
        "midnight_sun": day_runs(polar_day, timestamps),
        "polar_night": day_runs(polar_night, timestamps),
        "white_nights": day_runs(white_nights, timestamps),
        "nights": nights,
    }
    memo[key] = result
    return result


def year_day_facts(year: dict) -> dict[str, list[dict]]:
    """Days worth an all-day event because something changes that day, by local date."""
    days = year["days"]
    n = len(days)
    facts: dict[str, list[dict]] = {}

    def add(index: int, fact: dict) -> None:
        facts.setdefault(format_local_time(days[index]["timestamp"], ISO_DATE), []).append({"index": index} | fact)

    for event, field in (("sunrise", "sunrise_frac"), ("sunset", "sunset_frac")):
        values = [d[field] for d in days]
        for i in range(n):
            window = [values[(i + k + n) % n] for k in range(-20, 21)]
            if None in window:
                continue
            before = window[:20]
            after = window[21:]
            is_min = values[i] < min(before) and values[i] <= min(after)
            is_max = values[i] > max(before) and values[i] >= max(after)
            if not is_min and not is_max:
                continue
            # How many days around the turn stay within a minute of it
            stable = 1
            for direction in (1, -1):
                for distance in range(1, 60):
                    other = values[(i + direction * distance + n) % n]
                    if other is None or abs(other - values[i]) * 86400 > 60:
                        break
                    stable += 1
            add(i, {"kind": event + ("_earliest" if is_min else "_latest"), "stable": stable})

    hours = [d["daylength_h"] for d in days]
    for i in range(n - 1):
        if (hours[i] - 12) * (hours[i + 1] - 12) <= 0 and hours[i] != hours[i + 1]:
            closer = i if abs(hours[i] - 12) <= abs(hours[i + 1] - 12) else i + 1
            kind = "twelve_hours_rising" if hours[i + 1] > hours[i] else "twelve_hours_falling"
            add(closer, {"kind": kind})

    timestamps = [d["timestamp"] for d in days]
    for period in ("midnight_sun", "polar_night", "white_nights"):
        for start, end in year[period]:
            first = timestamps.index(start)
            last = timestamps.index(end)
            length = (last - first + n) % n + 1
            if length >= n:
                continue
            # A Night event belongs to its evening, so the first night without full darkness
            # is the evening before the first morning without astronomical dawn
            begins = (first - 1 + n) % n if period == "white_nights" else first
            add(begins, {"kind": f"{period}_begins", "days": length})
            add((last + 1) % n, {"kind": f"{period}_ends", "days": length})

    return facts


_SEASONS_NORTH = {
    "march_equinox": "spring_equinox",
    "june_solstice": "summer_solstice",
    "september_equinox": "autumn_equinox",
    "december_solstice": "winter_solstice",
}


_SEASONS_SOUTH = {
    "march_equinox": "autumn_equinox",
    "june_solstice": "winter_solstice",
    "september_equinox": "spring_equinox",
    "december_solstice": "summer_solstice",
}


def special_astronomical_events(year: int, lat: float) -> list[dict]:
    """Equinoxes and solstices of a year, named by the season they start at the latitude."""
    seasons = _SEASONS_NORTH if lat >= 0 else _SEASONS_SOUTH
    return [
        {"key": key, "season": seasons[key], "date": timestamp}
        for key, timestamp in calculate_equinox_solstice(year).items()
    ]
