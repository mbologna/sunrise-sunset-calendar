"""Helper functions for calendar generation.

iCalendar formatting, formatting of times and lengths, year facts, and the
text of each event description.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from itertools import pairwise
from typing import TypedDict

from . import cache
from .astronomy import calculate_equinox_solstice, moon_phases_between
from .clock import (
    ISO_DATE,
    LocalDate,
    current_zone,
    days_later,
    format_local_time,
    local,
    local_timestamp,
    utc_timestamp,
)
from .numbers import round_int
from .periods import LIGHTS, Span, light_of
from .strings import STRINGS, DayFactKind

S = STRINGS


class Carriers(TypedDict):
    """The twilight events that carry the Daylight and Night blocks, when those aren't events."""

    # The morning twilight nearest sunrise: the daylight, and how sunrise moved
    morning: str | None
    # The evening twilight nearest sunset: the night, which starts there, and how sunset moved
    evening: str | None
    # The last evening twilight: the dark sky, which follows it
    dark: str | None


class DaylightInfo(TypedDict):
    seconds: int
    change: int
    # Both None when sunrise or sunset is missing today or yesterday
    sunrise_shift: int | None
    sunset_shift: int | None


class NightInfo(TypedDict):
    seconds: int
    comparison: str | None
    moon: dict


class DayContext(TypedDict):
    """One day of the feed, as the event descriptions read it."""

    ev: dict
    spans: dict[str, Span | None]
    enabled: dict[str, bool]
    year: dict
    carriers: Carriers
    spans_tomorrow: dict[str, Span | None] | None
    daylight: DaylightInfo
    night: NightInfo
    # The 📊 block: the date's 24 hours as a bar, with each kind of light's share
    hours: str


# ============================================================================
# DURATIONS
# ============================================================================


def format_duration(seconds: int, with_seconds: bool = False) -> str:
    """A duration compactly: "9h 05m", "32m", or with seconds "2m 05s".

    Seconds are shown only when asked for and under an hour; otherwise the
    value is rounded to the minute. The sign is ignored.
    """
    units = S["units"]
    seconds = abs(seconds)
    if with_seconds and seconds < 3600:
        if seconds < 60:
            return units["seconds"].format(seconds)
        return units["minutes_seconds"].format(seconds // 60, seconds % 60)
    minutes = round_int(seconds / 60)
    if minutes < 60:
        return units["minutes"].format(minutes)
    return units["hours_minutes"].format(minutes // 60, minutes % 60)


def format_signed_duration(seconds: int) -> str:
    """A signed duration rounded to the minute, with a true minus sign as every other change: "+15m", "−1h 05m"."""
    return ("−" if seconds <= -30 else "+") + format_duration(seconds)


# ============================================================================
# ICALENDAR
# ============================================================================


def ical_text_property(name: str, text: str) -> str:
    """A TEXT property line per RFC 5545: escaped, then folded at 75 octets.

    Folding never splits a multibyte UTF-8 character: a line ends before the
    first character that would take it past 75 octets, and each continuation
    line starts with a space.
    """
    # Backslashes first, so the escapes added below are not doubled
    text = text.replace("\\", "\\\\")
    text = text.replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")
    text = text.replace(",", "\\,").replace(";", "\\;")

    line = name + ":" + text
    data = line.encode("utf-8", "surrogateescape")
    n = len(data)
    if n <= 75:
        return line + "\r\n"
    parts = []
    start = 0
    room = 75
    while n - start > room:
        cut = start + room
        # Never cut inside a character: back up over UTF-8 continuation bytes
        while 0x80 <= data[cut] <= 0xBF:
            cut -= 1
        parts.append(data[start:cut])
        start = cut
        room = 74
    parts.append(data[start:])
    return b"\r\n ".join(parts).decode("utf-8", "surrogateescape") + "\r\n"


def format_ical_description(text: str) -> str:
    return ical_text_property("DESCRIPTION", text)


# ============================================================================
# MOON NAMES
# ============================================================================


def get_moon_phase_emoji(phase_name: str, lat: float = 0.0) -> str:
    """The moon phase emoji as the moon looks from the observer's hemisphere."""
    return S["moon_phases"].get(phase_name, S["moon_phase_unknown"])[1 if lat < 0 else 0]


def moon_phase_name(phase_name: str) -> str:
    return S["moon_phases"].get(phase_name, S["moon_phase_unknown"])[2]


# ============================================================================
# FORMATTING
# ============================================================================


def format_local(timestamp: int, fmt: str = "time") -> str:
    """A timestamp in one of the strings' date formats, in the default time zone."""
    return format_local_time(timestamp, S["formats"][fmt])


def format_time(timestamp: int | None) -> str:
    """A time of day, or a dash when the event does not occur."""
    return S["none"] if timestamp is None else format_local(timestamp)


def format_range_bar(seconds: int, shortest: int, longest: int, width: int = 10) -> str:
    """Where a length sits in the year's range, as a marker on a track: "9h 08m ─●──────── 15h 14m".

    A marker rather than a fill: a filled bar needs an "empty" colour, and in dark mode a white square
    glows while a black one vanishes, so a fill reads backwards. Both characters take one column.
    """
    span = longest - shortest
    cell = round_int((seconds - shortest) / span * (width - 1)) if span > 0 else (width - 1) // 2
    cell = max(0, min(width - 1, cell))
    labels = S["labels"]
    track = labels["year_track"] * cell + labels["year_marker"] + labels["year_track"] * (width - 1 - cell)
    return format_duration(shortest) + " " + track + " " + format_duration(longest)


def format_hours_block(timeline: dict, day: LocalDate) -> str:
    """The date's hours as a bar of two-hour cells from midnight to midnight, then each kind of light
    with its length and share: "00 🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦 24", "🟨 Daylight · 8h 59m · 37%".

    A cell shows the light that fills most of it, the brighter on a tie. A light the date has always
    gets a cell, the one it fills most, so an hour of polar daylight still shows. Kinds the date lacks
    are left out of the list: under the midnight sun it is daylight alone.
    """
    texts = S["hours"]
    midnights = (day.set_time(0, 0).ts, day.add_days(1).set_time(0, 0).ts)
    bounds = [day.set_time(hour, 0).ts for hour in range(0, 24, 2)] + [midnights[1]]
    overlaps = []
    for cell_start, cell_end in pairwise(bounds):
        overlap = dict.fromkeys(LIGHTS, 0)
        for start, end, kind in timeline["segments"]:
            overlap[light_of(kind)] += max(0, min(end, cell_end) - max(start, cell_start))
        overlaps.append(overlap)
    cells = [max(LIGHTS, key=overlap.__getitem__) for overlap in overlaps]
    for light in LIGHTS:
        if light not in cells:
            # The cell it fills most, among those it is in whose light keeps another cell
            spare = [
                (overlaps[i][light], i)
                for i, cell in enumerate(cells)
                if overlaps[i][light] > 0 and cells.count(cell) > 1
            ]
            if spare:
                cells[max(spare)[1]] = light

    lines = [
        S["headers"]["hours"].format(round_int((midnights[1] - midnights[0]) / 3600)),
        texts["bar"].format("".join(texts["cells"][cell] for cell in cells)),
    ]
    for light in LIGHTS:
        seconds = timeline["seconds"][light]
        if seconds > 0:
            share = f"{timeline['percent'][light]}%"
            lines.append(
                texts["line"].format(texts["cells"][light], texts["names"][light], format_duration(seconds), share)
            )
    return "\n".join(lines)


def format_extremes(
    kind: str, seconds: int, shortest: tuple[int, int], longest: tuple[int, int], lengths: list[int]
) -> list[str]:
    """Today among the year's days (or nights): the shortest and the longest, then its rank.

    "Shortest Dec 21 · +29m (+5.2%)", "Longer than 58 of 365 days (16%)". On the extreme day itself, a
    line naming it stands in for the rank and for that extreme.
    """
    texts = S["year"][kind]

    def day(ts: int) -> str:
        return format_local(ts, "date_short")

    def versus(text: str, extreme: tuple[int, int]) -> str:
        # Seconds matter only for a gap under a minute
        diff = seconds - extreme[0]
        return text.format(day(extreme[1]), format_signed_length(diff, abs(diff) < 60, extreme[0]))

    # Only the extreme day itself, allowing for rounding
    if seconds - shortest[0] <= 2:
        return [texts["is_shortest"], versus(texts["longest"], longest)]
    if longest[0] - seconds <= 2:
        return [texts["is_longest"], versus(texts["shortest"], shortest)]
    shorter = sum(1 for length in lengths if length < seconds)
    rank = texts["rank"].format(shorter, len(lengths), f"{round_int(100 * shorter / len(lengths))}%")
    return [versus(texts["shortest"], shortest), versus(texts["longest"], longest), rank]


def format_comparison(diff_seconds: int, referent: str, base: int) -> str:
    """A length against an earlier one, the change first and in words: "1m 50s shorter than yesterday
    (−0.3%)", the percentage of base. From ten minutes (near the poles) to the minute, as sunrise's shift,
    which also keeps "59m shorter than last night" within a popup line."""
    texts = S["comparisons"]
    if diff_seconds == 0:
        return texts["same"].format(referent)
    length = format_duration(diff_seconds, abs(diff_seconds) < 600)
    line = texts["longer" if diff_seconds > 0 else "shorter"].format(length, referent)
    percent = format_percent(diff_seconds, base)
    return line if percent is None else texts["percent"].format(line, percent)


def format_signed_length(diff_seconds: int, with_seconds: bool, base: int) -> str:
    """A change in length with its sign and, when it shows, its percentage of base: "+29m (+5.2%)"."""
    length = ("+" if diff_seconds > 0 else "−") + format_duration(diff_seconds, with_seconds)
    percent = format_percent(diff_seconds, base)
    return length if percent is None else S["comparisons"]["percent"].format(length, percent)


def format_percent(diff: float, base: float) -> str | None:
    """A signed percentage of base: "−0.3%", "+5.2%", "−37%".

    One decimal under 10%, whole numbers from there, and a true minus sign. None when there is
    nothing to compare against (a base of zero) or the change rounds to 0.0%.
    """
    if base <= 0:
        return None
    value = 100 * diff / base
    sign = "+" if value > 0 else "−"
    magnitude = round(abs(value), 1)
    if magnitude == 0:
        return None
    return sign + (f"{magnitude:.1f}" if magnitude < 10 else str(round_int(abs(value)))) + "%"


def format_clock_shift(shift_seconds: int) -> str:
    """How far an event moved on the clock since the day before: "1m 18s later".

    From ten minutes (polar days, where sunrise can move by most of an hour), to the minute.
    """
    texts = S["clock"]
    if abs(shift_seconds) < 1:
        return texts["same"]
    length = format_duration(shift_seconds, abs(shift_seconds) < 600)
    return texts["later" if shift_seconds > 0 else "earlier"].format(length)


def schedule_entry(start: int | None, end: int | None, label: str, note: str | None, whole: str = "all_day") -> str:
    """One schedule entry, time first, then an optional indented note. Without either end it lasts the
    whole of its day, or its night when whole is "all_night"."""
    texts = S["schedule"]
    if start is None:
        when = texts[whole] if end is None else texts["until"].format(format_local(end))
    elif end is None:
        when = texts["from"].format(format_local(start))
    else:
        when = format_local(start) + "–" + format_local(end)
    line = texts["entry"].format(when, label)
    return line + "\n" + ("" if note is None else texts["indent"] + note + "\n")


def format_schedule_span(label: str, span: Span, note: str) -> str:
    """One twilight as a schedule entry."""
    return schedule_entry(span[0], span[1], label, note)


def format_moon_section(moon: dict) -> str:
    """The moon during the night: phase, a principal phase that night, then in time order its rises and
    sets and the moonless parts of the dark sky, and how much the moon brightens it.

    A moonless part names the moonrise or moonset that bounds it ("Moonless from 18:25 to moonrise
    00:44"), so that rise or set gets no line of its own.
    """
    texts = S["moon"]
    lat = moon.get("lat", 0.0)
    lit = round_int(moon["illumination"])
    emoji = get_moon_phase_emoji(moon["phase_name"], lat)

    lines = [texts["current"].format(moon_phase_name(moon["phase_name"]), lit)]
    # A principal phase that happens during the night, to the minute
    if moon.get("night") is not None:
        for phase in moon_phases_between(moon["night"][0], moon["night"][1]):
            lines.append(texts["exact"].format(moon_phase_name(phase["name"]), format_local(phase["timestamp"])))
    if moon.get("rise_set") is None or moon.get("night") is None:
        return S["headers"]["moon"].format(emoji) + "\n" + "\n".join(lines) + "\n"

    events = moon["rise_set"]["events"]
    sets = {at for kind, at in events if kind == "set"}
    rises = {at for kind, at in events if kind == "rise"}
    # Only the dark sky can be moonless in a way that matters: twilight already brightens the rest
    windows: list[list[int]] = []
    if moon.get("dark") is not None:
        dark_start, dark_end = moon["dark"]
        windows = [
            [max(start, dark_start), min(end, dark_end)]
            for start, end in moonless_windows(moon["rise_set"], moon["night"][0], moon["night"][1])
            if min(end, dark_end) > max(start, dark_start)
        ]
    bounding = {w[0] for w in windows if w[0] in sets} | {w[1] for w in windows if w[1] in rises}
    entries = [
        (at, (texts["rise"] if kind == "rise" else texts["set"]).format(format_local(at)))
        for kind, at in events
        if at not in bounding
    ]
    if moon.get("dark") is not None:
        whole = dark_end - dark_start
        # The summaries stand at the start of the dark sky, so the lines keep time order
        if not windows:
            lines += [text for _, text in sorted([*entries, (dark_start, texts["moonless_none"])])]
        elif len(windows) == 1 and windows[0][1] - windows[0][0] >= whole:
            lines += [text for _, text in sorted([*entries, (dark_start, texts["moonless_all"])])]
        else:
            entries += [(w[0], moonless_line(w, w[0] in sets, w[1] in rises)) for w in windows]
            lines += [text for _, text in sorted(entries)]
        up_at_all = not windows or len(windows) > 1 or windows[0][1] - windows[0][0] < whole
        if up_at_all:
            lines.append(texts["impact"]["dark" if lit < 25 else ("partial" if lit <= 75 else "bright")])
    else:
        lines += [text for _, text in sorted(entries)]

    return S["headers"]["moon"].format(emoji) + "\n" + "\n".join(lines) + "\n"


def moonless_line(window: list[int], after_set: bool, until_rise: bool) -> str:
    """A moonless part of the dark sky, naming the moonset or moonrise that bounds it."""
    texts = S["moon"]
    start, end = format_local(window[0]), format_local(window[1])
    if after_set and until_rise:
        # "moonset … to moonrise …" would not fit a popup line
        return texts["window_set_rise"].format(start, end)
    return texts["window"].format(
        texts["from_set"].format(start) if after_set else start,
        texts["to_rise"].format(end) if until_rise else end,
    )


def moonless_windows(rise_set: dict, start: int, stop: int) -> list[list[int]]:
    """The parts of [start, stop] when the moon is below the horizon."""
    windows = []
    down_since = None if rise_set["up_at_start"] else start
    for kind, at in rise_set["events"]:
        if kind == "set":
            down_since = at
        elif down_since is not None:
            windows.append([down_since, at])
            down_since = None
    if down_since is not None:
        windows.append([down_since, stop])
    return windows


# ============================================================================
# YEAR PROFILE
# ============================================================================


def get_year_profile(lat: float, lon: float, year: int, utc_offset: float) -> list[dict]:
    """Solar calculations for every day of a year at one fixed UTC offset.

    Each day also has its local noon ("timestamp") and the instant its fractions count from ("midnight").
    """
    from .astronomy import calculate_sun_times

    key = f"{lat:.4f}:{lon:.4f}:{year}:{utc_offset:.2f}"
    store = cache.get().year_profile
    if key not in store:
        profile = []
        days_in_year = 366 if _is_leap(year) else 365
        for day in range(1, days_in_year + 1):
            timestamp = local_timestamp(year, 1, day, 12, 0, 0)
            y, m, d = _local_parts(timestamp)
            midnight = utc_timestamp(y, m, d, 0, 0, 0) - round_int(utc_offset * 3600)
            profile.append(
                {"timestamp": timestamp, "midnight": midnight} | calculate_sun_times(y, m, d, lat, lon, utc_offset)
            )
        store[key] = profile
    return store[key]


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _local_parts(timestamp: int) -> tuple[int, int, int]:
    lt = local(timestamp)
    return lt.year, lt.month, lt.day


def get_week_summary(week_start: int, lat: float, lon: float, utc_offset: float) -> dict:
    """Daylight over the seven days from week_start: first and last lengths, change and trend."""
    from .astronomy import calculate_sun_times

    key = f"{week_start}:{lat:.4f}:{lon:.4f}:{utc_offset:.2f}"
    store = cache.get().week_summary
    if key in store:
        return store[key]

    lengths = []
    for i in range(7):
        parts = _local_parts(days_later(week_start, i))
        result = calculate_sun_times(*parts, lat, lon, utc_offset)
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


def format_runs(runs: list[list[int]]) -> str:
    """Date runs: "May 18 to Jul 25 and from Nov 28 to Jan 14"."""
    return S["range_join"].join(
        S["date_range"].format(format_local(run[0], "date_short"), format_local(run[1], "date_short")) for run in runs
    )


def twilight_bands() -> dict[str, dict]:
    """The six twilights: subscription flag, depression angles bounding them, and UID prefix."""
    return _TWILIGHT_BANDS


def _band(flag: str, deep: int, high: int, morning: bool, uid: str) -> dict:
    return {"flag": flag, "deep": deep, "high": high, "morning": morning, "uid": uid}


_TWILIGHT_BANDS = {
    "morning_astronomical": _band("astro", 18, 12, True, "morning-astronomical-twilight"),
    "morning_nautical": _band("nautical", 12, 6, True, "morning-nautical-twilight"),
    "morning_civil": _band("civil", 6, 0, True, "morning-civil-twilight"),
    "evening_civil": _band("civil", 6, 0, False, "evening-civil-twilight"),
    "evening_nautical": _band("nautical", 12, 6, False, "evening-nautical-twilight"),
    "evening_astronomical": _band("astro", 18, 12, False, "evening-astronomical-twilight"),
}


def _pick_first(values: list[float], target: float) -> int:
    for i, v in enumerate(values):
        if v == target:
            return i
    raise ValueError(target)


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


def year_summary(lat: float, lon: float, year: int, utc_offset: float) -> dict:
    """Facts about a location's year, derived from its year profile."""
    memo = cache.get().year_summary
    key = f"{lat:.4f}:{lon:.4f}:{year}:{utc_offset:.2f}:{current_zone()}"
    if key in memo:
        return memo[key]

    days = get_year_profile(lat, lon, year, utc_offset)
    timestamps = [d["timestamp"] for d in days]
    lengths = [d["daylength_h"] for d in days]

    def pick(values: list[float], choose: Callable[[list[float]], float]) -> list[float]:
        i = _pick_first(values, choose(values))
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


_TURN = re.compile(r"^(sunrise|sunset)_(earliest|latest)$")


def day_fact_text(fact: dict, ev: dict, year: dict) -> tuple[str, str]:
    """Title and description of a day fact from year_day_facts()."""
    texts = S["day_facts"]
    kind: DayFactKind = fact["kind"]

    m = _TURN.match(kind)
    if m:
        lines = [texts[kind]["lead"].format(format_local(ev[m.group(1)])), texts["stable"].format(fact["stable"])]
        # Say what the day length does meanwhile when it moves against the clock time
        hours = [d["daylength_h"] for d in year["days"]]
        lengthening = hours[(fact["index"] + 1) % len(hours)] > hours[fact["index"]]
        if (not lengthening) if m.group(1) == "sunset" else lengthening:
            lines.append(texts["trend"][kind])
        lines.append(texts["why"])
        return texts[kind]["title"], "\n".join(lines)

    value = format_duration(round_int(ev["daylength_h"] * 3600)) if kind.startswith("twelve_hours") else fact["days"]
    return texts[kind]["title"], texts[kind]["lead"].format(value)


def meteorological_fact(day: LocalDate, lat: float) -> tuple[str, str, str] | None:
    """The start of a meteorological season on the 1st of March, June, September and December.

    Outside the tropics only, where the four seasons by temperature apply.
    """
    texts = S["day_facts"]["meteorological"]
    month = day.month
    if day.day != 1 or month not in texts["seasons"] or abs(lat) < 23.44:
        return None
    season = texts["seasons"][month] if lat >= 0 else texts["opposite"][texts["seasons"][month]]
    return (
        season,
        texts["title"].format(season),
        texts["lead"].format(season, texts["months"][month], texts["marks"][season]),
    )


def location_facts(year: dict) -> list[str]:
    """Facts about the location for the calendar description, one sentence each."""
    texts = S["location_facts"]
    facts = []
    if not year["polar"]:
        facts.append(
            texts["range"].format(
                format_duration(round_int(year["daylight_min"][0] * 3600)),
                format_local(year["daylight_min"][1], "date_short"),
                format_duration(round_int(year["daylight_max"][0] * 3600)),
                format_local(year["daylight_max"][1], "date_short"),
            )
        )
    for fact in ("midnight_sun", "polar_night", "white_nights"):
        if year[fact]:
            facts.append(texts[fact].format(format_runs(year[fact])))
    return facts


# ============================================================================
# EQUINOXES AND SOLSTICES
# ============================================================================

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


def get_special_astronomical_events(year: int, lat: float) -> list[dict]:
    """Equinoxes and solstices of a year, named by the season they start at the latitude."""
    seasons = _SEASONS_NORTH if lat >= 0 else _SEASONS_SOUTH
    return [
        {"key": key, "season": seasons[key], "date": timestamp}
        for key, timestamp in calculate_equinox_solstice(year).items()
    ]


def season_description(event: dict, ev: dict, year: dict, lat: float) -> str:
    """An equinox or solstice at the feed's location, with facts about that day only.

    The moment and what it marks, then what the sun does (☀️ Sun) and the day's length (🔆 Day length).
    """
    texts = S["season_text"]
    seconds = round_int(ev["daylength_h"] * 3600)

    lines = [
        texts["moment"].format(texts["moment_names"][event["key"]], format_local(event["date"])),
        texts["sun"][event["key"]],
        texts["begins"].format(S["seasons"][event["season"]]["season"].lower()),
    ]
    sun: list[str] = []
    day: list[str] = []

    def versus(kind: str, extreme: list) -> str:
        length = round_int(extreme[0] * 3600)
        diff = seconds - length
        return S["year"]["daylight"][kind].format(
            format_local(extreme[1], "date_short"), format_signed_length(diff, abs(diff) < 60, length)
        )

    if event["season"].endswith("equinox"):
        if ev["sunrise"] is not None and ev["sunset"] is not None:
            sun.append(texts["east_west"])
        day.append(texts["daylight"].format(format_duration(seconds)))
        if 12 * 3600 <= seconds <= 12 * 3600 + 20 * 60:
            day.append(texts["near_12"])
        return section_text(lines, sun, day)

    noon = round_int(ev["noon_elevation"])

    # The year's extreme must be today's length and fall near the solstice
    def is_extreme(extreme: list) -> bool:
        return abs(ev["daylength_h"] - extreme[0]) * 3600 < 30 and abs(extreme[1] - event["date"]) <= 3 * 86400

    if event["season"] == "summer_solstice":
        if ev["polar"] != "day" and is_extreme(year["daylight_max"]):
            day += [texts["longest_day"].format(format_duration(seconds)), versus("shortest", year["daylight_min"])]
        # Outside the tropics the noon sun peaks at the solstice; inside, it passes overhead twice a year
        sun.append(S["labels"]["sun_peak"].format(format_local(ev["solar_noon"]), noon))
        sun.append(texts["noon_highest"] if abs(lat) >= abs(ev["declination"]) else texts["noon_tropics"])
    else:
        if ev["polar"] != "night" and is_extreme(year["daylight_min"]):
            day += [texts["shortest_day"].format(format_duration(seconds)), versus("longest", year["daylight_max"])]
        if ev["polar"] == "night":
            sun.append(texts["noon_below"].format(abs(noon)))
        elif ev["noon_elevation"] > 0:
            sun += [S["labels"]["sun_peak"].format(format_local(ev["solar_noon"]), noon), texts["noon_lowest"]]

    return section_text(lines, sun, day)


def section_text(lines: list[str], sun: list[str], day: list[str]) -> str:
    """Lines, then a ☀️ Sun and a 🔆 Daylight section, each left out when empty."""
    parts = ["\n".join(lines)]
    if sun:
        parts.append(S["headers"]["sun"] + "\n" + "\n".join(sun))
    if day:
        parts.append(S["headers"]["daylight_plain"] + "\n" + "\n".join(day))
    return "\n\n".join(parts)


# ============================================================================
# EVENT DESCRIPTIONS
# ============================================================================


def missing_boundaries(key: str, span: Span) -> tuple[bool, bool]:
    """Which of a twilight's boundary angles the sun fails to reach: (deep missing, shallow missing)."""
    morning = _TWILIGHT_BANDS[key]["morning"]
    return span[2 if morning else 3] == "solar_midnight", span[3 if morning else 2] == "solar_noon"


def twilight_details(key: str, span: Span, ev: dict, spans: dict[str, Span | None], enabled: dict[str, bool]) -> str:
    """The data lines of a twilight event: how it changes the sky, where it sits among today's twilights,
    then the sun's path on a day it misses one of the boundaries.

    The sequence comes only when another twilight of the same half-day is an event of its own: otherwise
    the event's schedule lists them all, with their times.
    """
    half = key.split("_")[0]
    others = [k for k, band in _TWILIGHT_BANDS.items() if k != key and k.startswith(half + "_")]
    own_events = any(enabled[_TWILIGHT_BANDS[k]["flag"]] and spans[k] is not None for k in others)
    lines = [twilight_note(key, span)] + ([format_sequence(key, spans)] if own_events else [])
    path = twilight_path(key, span, ev)
    if path is not None:
        lines.append(path)
    return "\n".join(lines)


def twilight_note(key: str, span: Span) -> str:
    """How a twilight changes the sky, start to end: the first line of its event and its note in a schedule.

    A civil twilight that never gets 6° down (solar midnight bounds it) has no first or last light.
    """
    unbounded = (key == "morning_civil" and span[2] == "solar_midnight") or (
        key == "evening_civil" and span[3] == "solar_midnight"
    )
    return S["supplemental"][key + "_unbounded" if unbounded else key]


def light_periods(ev: dict) -> list[tuple[str, int | None, int | None]]:
    """Today's blue hours (6° to 4° below) and golden hours (4° below to 6° above), in time order."""
    periods = []
    if ev["civil_begin"] is not None and ev["minus4_begin"] is not None:
        periods.append(("blue", ev["civil_begin"], ev["minus4_begin"]))

    if ev["plus6_begin"] is None and ev["plus6_end"] is None and ev["noon_elevation"] < 6:
        # The sun never climbs past 6°: one golden period around noon, if it gets above -4° at all
        if ev["minus4_begin"] is not None or ev["minus4_end"] is not None:
            periods.append(("golden", ev["minus4_begin"], ev["minus4_end"]))
        elif ev["midnight_elevation"] > -4:
            periods.append(("golden", None, None))
    else:
        # Morning and evening apart: the day the sun starts or stops staying above 6°, only one exists
        if ev["plus6_begin"] is not None:
            periods.append(("golden", ev["minus4_begin"], ev["plus6_begin"]))
        if ev["plus6_end"] is not None:
            periods.append(("golden", ev["plus6_end"], ev["minus4_end"]))

    if ev["minus4_end"] is not None and ev["civil_end"] is not None:
        periods.append(("blue", ev["minus4_end"], ev["civil_end"]))
    return periods


def grouped_light_periods(ev: dict) -> list[tuple[str, str, int | None, int | None]]:
    """Blue and golden hours with their part of the day: 'morning', 'evening' or 'midday'."""
    noon = ev["solar_noon"]
    grouped = []
    for kind, start, end in light_periods(ev):
        if end is not None and end <= noon:
            group = "morning"
        elif start is not None and start >= noon:
            group = "evening"
        else:
            group = "midday"
        grouped.append((group, kind, start, end))
    return grouped


def format_light_block(ev: dict) -> str:
    """Blue and golden hour for the Daylight event: a schedule under its header, or "" without either."""
    texts = S["light"]
    periods = light_periods(ev)
    if not periods:
        return ""
    if any(start is None and end is None for _, start, end in periods):
        body = texts["all_day"]
    else:
        body = "".join(schedule_entry(start, end, texts[kind], None) for kind, start, end in periods).rstrip("\n")
    return S["headers"]["light"] + "\n" + body


def light_entries(ev: dict, groups: list[str]) -> list[tuple[float, str]]:
    """Blue and golden hours as schedule entries (sort key, text), for calendars without Daylight."""
    texts = S["light"]
    entries = []
    for group, kind, start, end in grouped_light_periods(ev):
        if group in groups:
            entry = schedule_entry(start, end, texts[f"{kind}_entry"], texts[f"{kind}_note"])
            entries.append((start if start is not None else -math.inf, entry))
    return entries


def format_sequence(key: str, spans: dict[str, Span | None]) -> str:
    """Today's sequence with the current twilight bracketed: "Astro → Nautical → [Civil] → Sunrise".

    It runs from the night side, which every sequence reaches and so goes unsaid, to the sun: sunrise
    or sunset, or noon on a day the sun stays below the horizon. On a day solar noon or midnight stands
    in for a boundary, the data lines describe the sun's path.
    """
    texts = S["sequence"]
    morning = key.startswith("morning")
    keys = (
        ("morning_astronomical", "morning_nautical", "morning_civil")
        if morning
        else ("evening_civil", "evening_nautical", "evening_astronomical")
    )
    present = [(k, span) for k in keys if (span := spans[k]) is not None]
    items = [f"[{texts[k]}]" if k == key else texts[k] for k, _ in present]
    if morning:
        sun = "solar_noon" if present[-1][1][3] == "solar_noon" else "sunrise"
        return " → ".join([*items, texts[sun]])
    sun = "solar_noon" if present[0][1][2] == "solar_noon" else "sunset"
    return " → ".join([texts[sun], *items])


def twilight_path(key: str, span: Span, ev: dict) -> str | None:
    """The sun's path through a twilight on a day it misses one of the boundaries, or None."""
    deep_missing, high_missing = missing_boundaries(key, span)
    if not deep_missing and not high_missing:
        return None

    band = _TWILIGHT_BANDS[key]
    texts = S["about_dynamic"]
    noon = round_int(abs(ev["noon_elevation"]))
    midnight = round_int(abs(ev["midnight_elevation"]))
    civil = band["high"] == 0

    def at(key: str, angle: int) -> str:
        """A path's end at solar noon or midnight: "just below the horizon" where the angle rounds to 0°."""
        return texts[f"{key}_skimming"] if angle == 0 else texts[key].format(angle)

    if band["morning"]:
        start = at("from_midnight", midnight) if deep_missing else texts["from_angle"].format(band["deep"])
        if high_missing:
            end = at("to_noon", noon)
        elif civil:
            end = S["instants"]["sunrise"]
        else:
            end = texts["to_angle"].format(band["high"])
        path = texts["path_morning"].format(start, end)
    else:
        if high_missing:
            start = at("from_noon", noon)
        elif civil:
            start = S["instants"]["sunset"]
        else:
            start = texts["from_angle"].format(band["high"])
        end = at("to_midnight", midnight) if deep_missing else texts["to_angle"].format(band["deep"])
        path = texts["path_evening"].format(start, end)

    # A civil twilight that never reaches the horizon means the sun does not rise
    return texts["polar_night"] + path[:1].lower() + path[1:] if civil and high_missing else path


def twilight_about(key: str, span: Span) -> str:
    """The "About" section of a twilight, one paragraph: the sun's path, what you see and what it is good for."""
    about = S["about"][key]
    deep_missing, high_missing = missing_boundaries(key, span)
    # The usual angles are wrong on a day the data lines describe a different path
    angles = "" if (deep_missing or high_missing) else about["angles"] + " "
    good_for = S["labels"]["good_for"].format(about["good_for"])
    return S["headers"]["about"] + "\n" + angles + about["text"] + " " + good_for


def daylight_details(c: DayContext) -> str:
    """Daylight in numbers: the change since yesterday, and where the day sits among the year's days."""
    ev = c["ev"]
    d = c["daylight"]
    year = c["year"]
    labels = S["labels"]

    lines = [labels["midnight_sun"]] if ev["polar"] == "day" else []
    lines.append(format_comparison(d["change"], S["comparisons"]["yesterday"], d["seconds"] - d["change"]))
    shortest = (round_int(year["daylight_min"][0] * 3600), year["daylight_min"][1])
    longest = (round_int(year["daylight_max"][0] * 3600), year["daylight_max"][1])
    lines.append(labels["over_year"].format(format_range_bar(d["seconds"], shortest[0], longest[0])))
    # With polar day or night the extremes last weeks, so a single date (or a rank among ties) would mislead
    if not year["polar"]:
        lengths = [round_int(day["daylength_h"] * 3600) for day in year["days"]]
        lines += format_extremes("daylight", d["seconds"], shortest, longest, lengths)
    return "\n".join(lines) + "\n"


def sun_section(c: DayContext, part: str) -> str:
    """☀️ Sun: the sun's own events. "morning" has sunrise and the sun's highest point, "evening" sunset,
    "day" (the Daylight event) all three. "" when there is nothing to say."""
    d = c["daylight"]
    ev = c["ev"]
    labels = S["labels"]

    def crossing(name: str, shift: int | None) -> str:
        """Sunrise or sunset at its time, with how far it moved when yesterday had one too."""
        line = labels[name].format(format_local(ev[name]))
        return line if shift is None else labels["shifted"].format(line, format_clock_shift(shift))

    lines = []
    if part in ("morning", "day") and ev["sunrise"] is not None:
        lines.append(crossing("sunrise", d["sunrise_shift"]))
    if part in ("morning", "day") and c["spans"]["daylight"] is not None:
        lines += sun_peak_lines(ev)
    if part in ("evening", "day") and ev["sunset"] is not None:
        lines.append(crossing("sunset", d["sunset_shift"]))
    return "" if not lines else S["headers"]["sun"] + "\n" + "\n".join(lines)


def sun_peak_lines(ev: dict) -> list[str]:
    """Where the sun peaks, and under the midnight sun where it is lowest."""
    labels = S["labels"]
    # Refraction keeps the sun in sight with its centre just below the horizon: an angle that rounds
    # to 0° or below reads as skimming the horizon, not "-1° up"
    noon = round_int(ev["noon_elevation"])
    midnight = round_int(ev["midnight_elevation"])
    if ev["polar"] == "day" and noon <= 0:
        return [labels["sun_skimming_all_day"]]
    if ev["polar"] == "day":
        lowest = labels["sun_low_up"].format(midnight) if midnight > 0 else labels["sun_low_skimming"]
        return [
            labels["sun_peak"].format(format_local(ev["solar_noon"]), noon),
            labels["sun_low"].format(format_local(ev["solar_noon"] + 43200), lowest),
        ]
    if noon <= 0:
        return [labels["sun_peak_skimming"].format(format_local(ev["solar_noon"]))]
    return [labels["sun_peak"].format(format_local(ev["solar_noon"]), noon)]


def night_details(c: DayContext, header: str | None = None) -> str:
    """Night facts with the moon, shared by the Night event and the evening schedule; the facts go
    under header when given."""
    span = c["spans"]["night"]
    if span is None:
        raise ValueError("night_details() needs a day with a night")
    n = c["night"]
    labels = S["labels"]

    # Polar night: solar noon stands in for the start or end of the night
    noon_start = span[2] == "solar_noon"
    noon_end = span[3] == "solar_noon"
    lines = []
    if noon_start and noon_end:
        lines.append(labels["night_all_day"])
    elif noon_start or noon_end:
        lines.append(S["no_crossing"]["night_from_noon" if noon_start else "night_to_noon"])
    # Round-the-clock nights differ only by seconds of solar-noon drift: no change to give
    if not (noon_start and noon_end) and n["comparison"] is not None:
        lines.append(n["comparison"])

    nights = {i: length for i, length in enumerate(c["year"]["nights"]) if length is not None}
    if nights and not (noon_start and noon_end):
        days = [d["timestamp"] for d in c["year"]["days"]]
        lo = min(nights.values())
        hi = max(nights.values())
        shortest = (lo, days[next(k for k, v in nights.items() if v == lo)])
        longest = (hi, days[next(k for k, v in nights.items() if v == hi)])
        lines.append(labels["over_year"].format(format_range_bar(n["seconds"], shortest[0], longest[0])))
        # Polar years have no single shortest or longest night worth dating
        if not c["year"]["polar"]:
            lines += format_extremes("night", n["seconds"], shortest, longest, list(nights.values()))

    if header is not None and lines:
        lines.insert(0, header)
    return ("" if not lines else "\n".join(lines) + "\n\n") + format_moon_section(n["moon"])


def daylight_about(ev: dict) -> str:
    """The "About" section of the Daylight event."""
    text = S["about"]["daylight"]["text"]
    if light_periods(ev):
        text += " " + S["about_dynamic"]["light"]
    return S["headers"]["about"] + "\n" + text


def night_about() -> str:
    """The "About" section of the Night event."""
    return S["headers"]["about"] + "\n" + S["about"]["night"]["text"]


def build_dawn_supplemental(c: DayContext, key: str) -> tuple[str, str]:
    """The morning schedule (morning periods not subscribed to as events, in time order) and the
    Daylight details, on the morning twilight nearest daylight."""
    twilights = ("morning_astronomical", "morning_nautical", "morning_civil")
    carrier = c["carriers"]["morning"] == key
    # Without a Daylight event the photo light joins the schedule; the evening part goes on the
    # evening civil twilight instead when there is one, since later evening events start after it
    light: list[str] = []
    if carrier and not c["enabled"]["daylight"]:
        evening_civil = c["enabled"]["civil"] and c["spans"]["evening_civil"] is not None
        light = ["morning", "midday"] if evening_civil else ["morning", "midday", "evening"]
    return build_supplemental(c, "today", twilights, "daylight", carrier, light)


def build_dusk_supplemental(c: DayContext, key: str) -> tuple[str, str]:
    """The evening schedule and the Night details (counterpart of build_dawn_supplemental()). Without a
    Night event, the last evening twilight's schedule ends with the dark sky."""
    twilights = ("evening_civil", "evening_nautical", "evening_astronomical")
    light = ["evening"] if key == "evening_civil" and not c["enabled"]["daylight"] else []
    dark = dark_entry(c) if key == c["carriers"]["dark"] and not c["enabled"]["daylight"] else None
    extra = [] if dark is None else [dark]
    return build_supplemental(c, "tonight", twilights, "night", c["carriers"]["evening"] == key, light, extra)


def dark_entry(c: DayContext) -> tuple[float, str] | None:
    """The dark sky, astronomical night, as a schedule entry (sort key, text); None on a night that never
    gets fully dark. A solar-noon boundary (polar night) reads as "until" or "from", or "All night"."""
    span = c["spans"]["dark"]
    if span is None:
        return None
    start = None if span[2] == "solar_noon" else span[0]
    end = None if span[3] == "solar_noon" else span[1]
    return span[0], schedule_entry(start, end, S["schedule_names"]["dark"], S["supplemental"]["dark"], "all_night")


def build_night_schedule(c: DayContext) -> str:
    """🕒 Tonight on the Night event: this evening's twilights, the dark sky, then tomorrow morning's
    twilights. The twilights come only on a calendar with no twilight events, which list them otherwise."""
    enabled = c["enabled"]
    entries: list[tuple[float, str]] = []
    if not (enabled["civil"] or enabled["nautical"] or enabled["astro"]):
        for spans, keys in (
            (c["spans"], ("evening_civil", "evening_nautical", "evening_astronomical")),
            (c["spans_tomorrow"] or {}, ("morning_astronomical", "morning_nautical", "morning_civil")),
        ):
            for key in keys:
                span = spans.get(key)
                if span is not None:
                    entries.append(
                        (span[0], format_schedule_span(S["schedule_names"][key], span, twilight_note(key, span)))
                    )
    dark = dark_entry(c)
    if dark is not None:
        entries.append(dark)
    entries.sort(key=lambda e: e[0])
    return "" if not entries else S["headers"]["night_schedule"] + "\n" + "".join(e[1] for e in entries).rstrip("\n")


def build_supplemental(
    c: DayContext,
    header: str,
    twilights: tuple[str, ...],
    period: str,
    with_period: bool,
    light: list[str] | None = None,
    extra: list[tuple[float, str]] | None = None,
) -> tuple[str, str]:
    """A schedule of times in order, with any extra entries, and the details of the period it leads to,
    under a header with the period's times. Each is "" when empty."""
    entries = light_entries(c["ev"], light or []) + (extra or [])
    for key in twilights:
        span = c["spans"][key]
        if not c["enabled"][_TWILIGHT_BANDS[key]["flag"]] and span is not None:
            entries.append((span[0], format_schedule_span(S["schedule_names"][key], span, twilight_note(key, span))))

    details = ""
    span = c["spans"][period]
    if with_period and not c["enabled"]["daylight"] and span is not None:
        # The same headers as on the Daylight and Night events: the sun gives the times, 📊 the lengths
        if period == "daylight":
            text = S["headers"]["day_length"] + "\n" + daylight_details(c)
        else:
            text = night_details(c, S["headers"]["night_length"])
        details = c["hours"] + "\n\n" + text.rstrip("\n")
    entries.sort(key=lambda e: e[0])
    schedule = "" if not entries else S["headers"][header] + "\n" + "".join(e[1] for e in entries).rstrip("\n")
    return schedule, details
