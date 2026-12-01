"""The text of each event: its sections, schedules and explanations."""

from __future__ import annotations

import math
import re
from typing import TypedDict

from .astronomy import (
    moon_distance,
    moon_illumination,
    moon_phase,
    moon_phases_between,
    moon_position,
    moon_rise_set,
    sun_events,
)
from .clock import LocalDate
from .formatting import (
    format_clock_shift,
    format_comparison,
    format_duration,
    format_extremes,
    format_local,
    format_percent,
    format_range_bar,
    format_runs,
    format_signed_length,
    format_when,
    moon_phase_emoji,
    moon_phase_name,
    schedule_entry,
)
from .numbers import round_int
from .periods import Span
from .place import Place
from .strings import STRINGS, DayFactKind
from .year import week_summary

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
    # Each kind of light's whole-percentage share of the date, as the titles show it
    shares: dict[str, int]


def format_moon_section(moon: dict) -> str:
    """The moon during the night: phase, a principal phase that night, then in time order its rises and
    sets and the moonless parts of the dark sky, and how much the moon brightens it.

    A moonless part names the moonrise or moonset that bounds it ("Moonless from 18:25 to moonrise
    00:44"), so that rise or set gets no line of its own.
    """
    texts = S["moon"]
    lat = moon.get("lat", 0.0)
    lit = round_int(moon["illumination"])
    emoji = moon_phase_emoji(moon["phase_name"], lat)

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


def _band(flag: str, deep: int, high: int, morning: bool, uid: str) -> dict:
    return {"flag": flag, "deep": deep, "high": high, "morning": morning, "uid": uid}


# The six twilights: subscription flag, the depression angles bounding them, and UID prefix
TWILIGHT_BANDS = {
    "morning_astronomical": _band("astro", 18, 12, True, "morning-astronomical-twilight"),
    "morning_nautical": _band("nautical", 12, 6, True, "morning-nautical-twilight"),
    "morning_civil": _band("civil", 6, 0, True, "morning-civil-twilight"),
    "evening_civil": _band("civil", 6, 0, False, "evening-civil-twilight"),
    "evening_nautical": _band("nautical", 12, 6, False, "evening-nautical-twilight"),
    "evening_astronomical": _band("astro", 18, 12, False, "evening-astronomical-twilight"),
}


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


def missing_boundaries(key: str, span: Span) -> tuple[bool, bool]:
    """Which of a twilight's boundary angles the sun fails to reach: (deep missing, shallow missing)."""
    morning = TWILIGHT_BANDS[key]["morning"]
    return span[2 if morning else 3] == "solar_midnight", span[3 if morning else 2] == "solar_noon"


def twilight_note(key: str, span: Span) -> str:
    """How a twilight changes the sky, start to end: its note in a schedule.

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


def photo_groups(c: DayContext, key: str) -> list[str]:
    """The parts of the day whose blue and golden hours a twilight's schedule notes: the morning's (and a
    midday golden hour's) on the twilight nearest sunrise, the evening's on the one nearest sunset. Only
    without a Daylight event, which has a block of them, or events of their own."""
    if c["enabled"]["daylight"] or c["enabled"].get("photo"):
        return []
    groups = ["morning", "midday"] if c["carriers"]["morning"] == key else []
    return groups + (["evening"] if c["carriers"]["evening"] == key else [])


def photo_notes(ev: dict, groups: list[str]) -> dict[str, list[str]]:
    """The blue and golden hours of the given parts of the day as schedule notes, by kind:
    "📷 Blue hour 06:46–06:58"."""
    texts = S["light"]
    notes: dict[str, list[str]] = {"blue": [], "golden": []}
    for group, kind, start, end in grouped_light_periods(ev):
        if group in groups:
            whole = start is None and end is None
            note = texts["note_all_day"] if whole else texts[f"{kind}_entry"] + " " + format_when(start, end)
            notes[kind].append(note)
    return notes


def twilight_path(key: str, span: Span, ev: dict) -> str | None:
    """The sun's path through a twilight on a day it misses one of the boundaries, or None."""
    deep_missing, high_missing = missing_boundaries(key, span)
    if not deep_missing and not high_missing:
        return None

    band = TWILIGHT_BANDS[key]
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


def twilight_about(key: str, span: Span, ev: dict, light: bool = False) -> str:
    """The "About" section of a twilight, one paragraph: the sun's path, what you see and what it is good for,
    then what blue and golden hour mean when its schedule notes them (light). On a day it misses one of the
    boundaries, the sun's path that day replaces the usual angles."""
    about = S["about"][key]
    path = twilight_path(key, span, ev) or about["angles"]
    good_for = S["labels"]["good_for"].format(about["good_for"])
    text = path + " " + about["text"] + " " + good_for
    return S["headers"]["about"] + "\n" + text + (" " + S["about_dynamic"]["light"] if light else "")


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


def length_header(kind: str, span: Span) -> str:
    """🔆 Daylight or 🌙 Night ("day" or "night"), with the times the period runs: "🌙 Night 16:39–07:43".
    A period that solar noon or midnight bounds at both ends, polar day or night, runs around the clock
    and gets none; its first line says so."""
    header = S["headers"][f"{kind}_length"]
    turns = ("solar_noon", "solar_midnight")
    if span[2] in turns and span[3] in turns:
        return header
    return S["headers"]["length_range"].format(header, format_local(span[0]), format_local(span[1]))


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


def daylight_about(ev: dict, elev: int = 0, photo_events: bool = False) -> str:
    """The "About" section of the Daylight event, which says whose horizon the times are for, and what the
    blue and golden hours in it mean unless they are events of their own."""
    about = S["about"]["daylight"]
    text = about["text_elevated"].format(elev) if elev else about["text"]
    if light_periods(ev) and not photo_events:
        text += " " + S["about_dynamic"]["light"]
    return S["headers"]["about"] + "\n" + text


def night_about() -> str:
    """The "About" section of the Night event."""
    return S["headers"]["about"] + "\n" + S["about"]["night"]["text"]


def build_dawn_supplemental(c: DayContext, key: str) -> tuple[str, str]:
    """The morning schedule (the morning twilights and the sunrise, in time order) and the Daylight
    details, on the morning twilight nearest daylight."""
    twilights = ("morning_astronomical", "morning_nautical", "morning_civil")
    carrier = c["carriers"]["morning"] == key
    light = photo_notes(c["ev"], photo_groups(c, key))
    return build_supplemental(c, "today", twilights, key, "daylight", carrier, light)


def build_dusk_supplemental(c: DayContext, key: str) -> tuple[str, str]:
    """The evening schedule and the Night details (counterpart of build_dawn_supplemental()). Without a
    Night event, the last evening twilight's schedule ends with the dark sky."""
    twilights = ("evening_civil", "evening_nautical", "evening_astronomical")
    light = photo_notes(c["ev"], photo_groups(c, key))
    dark = dark_entry(c) if key == c["carriers"]["dark"] and not c["enabled"]["daylight"] else None
    extra = [] if dark is None else [dark]
    return build_supplemental(c, "tonight", twilights, key, "night", c["carriers"]["evening"] == key, light, extra)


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
                        (span[0], schedule_entry(span[0], span[1], S["schedule_names"][key], twilight_note(key, span)))
                    )
    dark = dark_entry(c)
    if dark is not None:
        entries.append(dark)
    entries.sort(key=lambda e: e[0])
    return "" if not entries else S["headers"]["night_schedule"] + "\n" + "".join(e[1] for e in entries).rstrip("\n")


def own_entries(
    ev: dict, key: str, span: Span | None, sun_notes: list[str], own_notes: list[str]
) -> list[tuple[float, str]]:
    """A twilight in its own event's schedule, marked, with how it changes the sky, where its light is
    and any own_notes, and the sunrise it leads to or the sunset it starts from, with any sun_notes
    (sort key, text).

    The light sits over today's sunrise or sunset point, so without one there is no direction. The
    sunset comes first: it shares its time with evening civil twilight, and the schedule's sort keeps
    the order.
    """
    morning = TWILIGHT_BANDS[key]["morning"]
    instant = "sunrise" if morning else "sunset"
    entries: list[tuple[float, str]] = []
    if span is None:
        return entries
    indent = S["schedule"]["indent"]
    notes = [twilight_note(key, span)]
    if ev[instant] is not None:
        line = S["schedule"]["entry"].format(format_local(ev[instant]), S["schedule_names"][instant])
        entries.append((ev[instant], line + "\n" + "".join(indent + n + "\n" for n in sun_notes)))
        azimuth = ev[f"{instant}_azimuth"]
        light = S["own_entry"]["light_morning" if morning else "light_evening"]
        notes.append(light.format(compass_point(azimuth), round_int(azimuth) % 360))
    note = ("\n" + indent).join(notes + own_notes)
    entries.append((span[0], S["schedule"]["own"] + schedule_entry(span[0], span[1], S["schedule_names"][key], note)))
    return entries


def build_supplemental(
    c: DayContext,
    header: str,
    twilights: tuple[str, ...],
    own: str,
    period: str,
    with_period: bool,
    light: dict[str, list[str]] | None = None,
    extra: list[tuple[float, str]] | None = None,
) -> tuple[str, str]:
    """A schedule of times in order, with any extra entries, and the details of the period it leads to,
    under a header with the period's times. Each is "" when empty. The schedule lists every twilight of
    the half-day; own is the twilight whose event it is, marked and listed with the sunrise it leads to
    or the sunset it starts from. light holds the blue and golden hours to note (photo_notes())."""
    ev = c["ev"]
    light = light or {}
    # Blue hour lies inside civil twilight; golden hour spans the sunrise or sunset, and goes with civil
    # twilight too on a day without one
    instant = "sunrise" if TWILIGHT_BANDS[own]["morning"] else "sunset"
    golden = light.get("golden", [])
    civil_notes = light.get("blue", []) + (golden if ev[instant] is None else [])

    def civil(key: str) -> list[str]:
        return civil_notes if TWILIGHT_BANDS[key]["flag"] == "civil" else []

    entries = own_entries(ev, own, c["spans"][own], golden, civil(own)) + (extra or [])
    for key in twilights:
        span = c["spans"][key]
        if key != own and span is not None:
            note = ("\n" + S["schedule"]["indent"]).join([twilight_note(key, span), *civil(key)])
            entries.append((span[0], schedule_entry(span[0], span[1], S["schedule_names"][key], note)))

    details = ""
    span = c["spans"][period]
    if with_period and not c["enabled"]["daylight"] and span is not None:
        # The same headers as on the Daylight and Night events, with the times; 📊 gives the lengths
        if period == "daylight":
            text = length_header("day", span) + "\n" + daylight_details(c)
        else:
            text = night_details(c, length_header("night", span))
        details = c["hours"] + "\n\n" + text.rstrip("\n")
    entries.sort(key=lambda e: e[0])
    schedule = "" if not entries else S["headers"][header] + "\n" + "".join(e[1] for e in entries).rstrip("\n")
    return schedule, details


def week_description(day: LocalDate, ev: dict, place: Place) -> tuple[str, str]:
    """The weekly summary from Sunday day: its title and, in the sections the other events use, the sun's
    times, the daylight and the moon's principal phases."""
    lat = place.lat
    week = week_summary(day.ts, place, ev["utc_offset"])
    texts = S["week"]
    phases = moon_phases_between(day.ts, day.add_days(7).ts)
    if phases:
        emoji = moon_phase_emoji(phases[0]["name"], lat)
        moon_lines = [
            S["moon"]["phase_at"].format(moon_phase_name(p["name"]), format_local(p["timestamp"], "datetime"))
            for p in phases
        ]
    else:
        phase_name = moon_phase(day.ts)["phase_name"]
        emoji = moon_phase_emoji(phase_name, lat)
        moon_lines = [S["moon"]["phase_now"].format(moon_phase_name(phase_name))]

    sections = [texts["range"]]
    # Clock times people notice: in December sunsets stop getting earlier while sunrises keep getting later
    saturday = sun_events(day.add_days(6), place)
    if None not in (ev["sunrise"], ev["sunset"], saturday["sunrise"], saturday["sunset"]):
        sections.append(
            S["headers"]["sun"]
            + "\n"
            + texts["sunrise"].format(format_local(ev["sunrise"]), format_local(saturday["sunrise"]))
            + "\n"
            + texts["sunset"].format(format_local(ev["sunset"]), format_local(saturday["sunset"]))
        )
    start_length, end_length = round_int(week["start_length"]), round_int(week["end_length"])
    lengths = texts["daylight"].format(format_duration(start_length), format_duration(end_length))
    percent = format_percent(end_length - start_length, start_length)
    if percent is not None:
        lengths = S["comparisons"]["percent"].format(lengths, percent)
    sections.append(S["headers"]["daylight_plain"] + "\n" + lengths)
    sections.append(S["headers"]["moon"].format(emoji) + "\n" + "\n".join(moon_lines))

    summary = S["week_titles"][week["trend"]].format(format_duration(round_int(week["total_change"])))
    return summary, "\n\n".join(sections)


# The mean distance of the moon, and the full moons near enough or far enough to be called super or micro
_MEAN_MOON_KM = 384_400
_SUPERMOON_KM = 360_000
_MICROMOON_KM = 405_000


def moon_phase_text(phase: dict, day: LocalDate, place: Place) -> tuple[str, str]:
    """A principal phase's all-day event: its moment, the date's moonrise and moonset, whether it is a
    supermoon, a micromoon or a blue moon, and what the phase means."""
    texts = S["moon_events"]
    name = phase["name"]
    lit = round_int(moon_illumination(phase["timestamp"]))
    lines = [texts["moment"].format(moon_phase_name(name), format_local(phase["timestamp"]), lit)]
    for kind, at in moon_rise_set(day.ts, day.add_days(1).ts, place)["events"]:
        lines.append((S["moon"]["rise"] if kind == "rise" else S["moon"]["set"]).format(format_local(at)))
    if name == "Full Moon":
        km = moon_distance(phase["timestamp"])
        if km < _SUPERMOON_KM or km > _MICROMOON_KM:
            kind = "supermoon" if km < _SUPERMOON_KM else "micromoon"
            lines.append(texts[kind].format(round_int(km / 100) * 100))
            lines.append(texts[f"{kind}_size"].format(abs(round_int(100 * (_MEAN_MOON_KM / km - 1)))))
        month_start = LocalDate(day.wall.replace(day=1), day.tz)
        if any(p["name"] == "Full Moon" for p in moon_phases_between(month_start.ts, phase["timestamp"])):
            lines.append(texts["blue_moon"])
    title = texts["title"].format(moon_phase_emoji(name, place.lat), moon_phase_name(name))
    return title, "\n".join(lines) + "\n\n" + S["headers"]["about"] + "\n" + texts["about"][name]


def lunar_eclipse_text(eclipse: dict, place: Place) -> tuple[str, str] | None:
    """A lunar eclipse's all-day event: when it is greatest, how deep, and what happens; None when the moon
    is below the place's horizon at its greatest."""
    altitude, _, up = moon_position(eclipse["timestamp"], place)
    if not up:
        return None
    texts = S["moon_events"]
    kind = eclipse["kind"]
    depth = (
        texts["eclipse_total"]
        if kind == "Total"
        else texts["eclipse_partial"].format(round_int(100 * eclipse["magnitude"]))
    )
    lines = [texts["eclipse_greatest"].format(format_local(eclipse["timestamp"]), max(0, round_int(altitude))), depth]
    return texts["eclipse_titles"][kind], "\n".join(lines) + "\n\n" + S["headers"]["about"] + "\n" + texts[
        "eclipse_about"
    ][kind]


def compass_point(azimuth: float) -> str:
    """The nearest of the 16 compass points to an azimuth in degrees from north: 239° is WSW."""
    points = S["photo"]["compass"]
    return points[round_int(azimuth / 22.5) % len(points)]


def photo_text(
    group: str, kind: str, start: int | None, end: int | None, ev: dict, place: Place, phase: str
) -> tuple[str, str]:
    """A golden or blue hour's event, laid out like a twilight's: a schedule of its part of the day's blue and
    golden hours and the sunrise or sunset, its own entry marked with what the light does and where it comes
    from; the moon during it (phase is the day's, for the emoji); then the sun's path, what the light is and
    what it is good for. start and end are None where solar midnight bounds it."""
    texts = S["photo"]
    key = f"{group}_{kind}"
    indent = S["schedule"]["indent"]
    # Where to look: the light comes from the sunrise or sunset point; a midday golden hour spans both
    instant = {"morning": "sunrise", "evening": "sunset"}.get(group)
    entries: list[tuple[float, str]] = []
    for name in [instant] if instant is not None else ["sunrise", "sunset"]:
        if ev[name] is not None:
            line = S["schedule"]["entry"].format(format_local(ev[name]), S["schedule_names"][name])
            entries.append((ev[name], line + "\n"))
    # A golden hour around noon joins both halves of the day: the morning and evening schedules list it,
    # and its own lists the whole day
    groups = {"morning": ("morning", "midday"), "evening": ("midday", "evening")}.get(
        group, ("morning", "midday", "evening")
    )
    for g, k, a, b in grouped_light_periods(ev):
        if g not in groups:
            continue
        own = g == group and k == kind
        notes = [S["light"][f"{k}_note"]]
        if own and instant is not None and ev[instant] is not None:
            azimuth = ev[f"{instant}_azimuth"]
            light = S["own_entry"]["light_morning" if group == "morning" else "light_evening"]
            notes.append(light.format(compass_point(azimuth), round_int(azimuth) % 360))
        entry = schedule_entry(a, b, texts["entries"][k], ("\n" + indent).join(notes))
        entries.append((a if a is not None else -math.inf, (S["schedule"]["own"] if own else "") + entry))
    entries.sort(key=lambda e: e[0])
    header = S["headers"][{"morning": "today", "evening": "tonight"}.get(group, "midday")]
    parts = [header + "\n" + "".join(e[1] for e in entries).rstrip("\n")]

    whole_day = start is None and end is None
    if not whole_day:
        noon = ev["solar_noon"]
        a = start if start is not None else noon - 43200
        b = end if end is not None else noon + 43200
        moon = moon_rise_set(a, b, place)
        lines = []
        if not moon["events"]:
            up = texts["moon_up"].format(round_int(moon_illumination(a))) if moon["up_at_start"] else None
            lines.append(up or texts["moon_down"])
        for event, at in moon["events"]:
            lines.append((S["moon"]["rise"] if event == "rise" else S["moon"]["set"]).format(format_local(at)))
        parts.append(S["headers"]["moon"].format(moon_phase_emoji(phase, place.lat)) + "\n" + "\n".join(lines))

    # The usual path only on a day the sun crosses both of the period's angles
    if whole_day:
        path = S["light"]["all_day"] + " "
    else:
        path = texts["path"][key] + " " if start is not None and end is not None else ""
    parts.append(S["headers"]["about"] + "\n" + path + texts["about"][kind])
    return texts["titles"][key], "\n\n".join(parts)
