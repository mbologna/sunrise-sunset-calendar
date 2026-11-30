"""How the feed writes lengths, times, percentages and changes, and the pieces every description shares."""

from __future__ import annotations

from itertools import pairwise

from .clock import LocalDate, format_local_time
from .numbers import round_int
from .periods import LIGHTS, light_of
from .strings import STRINGS

S = STRINGS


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


def moon_phase_emoji(phase_name: str, lat: float = 0.0) -> str:
    """The moon phase emoji as the moon looks from the observer's hemisphere."""
    return S["moon_phases"].get(phase_name, S["moon_phase_unknown"])[1 if lat < 0 else 0]


def moon_phase_name(phase_name: str) -> str:
    return S["moon_phases"].get(phase_name, S["moon_phase_unknown"])[2]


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


def format_runs(runs: list[list[int]]) -> str:
    """Date runs: "May 18 to Jul 25 and from Nov 28 to Jan 14"."""
    return S["range_join"].join(
        S["date_range"].format(format_local(run[0], "date_short"), format_local(run[1], "date_short")) for run in runs
    )
