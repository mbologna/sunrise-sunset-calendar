"""The periods of a solar day: daylight, the six twilights, the night and its dark sky."""

from __future__ import annotations

from itertools import pairwise

from .astronomy import sun_events
from .clock import LocalDate
from .place import Place

# A calendar period: start, end, and the instants that bound it ("sunrise", "solar_noon", ...)
Span = tuple[int, int, str, str]

# What each period of the day's timeline is, by the sun's altitude, as the JSON names it. The night,
# sunset to sunrise, is not among them: it holds the evening twilights, the dark sky and the morning ones.
PERIOD_KINDS = {
    "morning_astronomical": "astronomical_twilight",
    "morning_nautical": "nautical_twilight",
    "morning_civil": "civil_twilight",
    "daylight": "daylight",
    "evening_civil": "civil_twilight",
    "evening_nautical": "nautical_twilight",
    "evening_astronomical": "astronomical_twilight",
    "dark": "dark",
}
# The two kinds of light a day is split into, brightest first: the sun up, and the sun down
LIGHTS = ("daylight", "night")


def solar_spans(ev: dict, nxt: dict) -> dict[str, Span | None]:
    """Split one day into calendar periods, from morning astronomical twilight to night.

    The night runs from sunset to the next sunrise, over the evening twilights, the dark sky
    (astronomical night, "dark") and the next morning's twilights. When the sun never crosses one of a twilight's altitudes, solar noon or
    solar midnight stands in, so polar days and white nights yield
    continuous, well-ordered periods. Each period also names the instants
    that bound it: (start, end, start instant, end instant).
    """
    noon = ev["solar_noon"]
    # At a pole the year's one sunrise or sunset can come on the other side of noon: it bounds the
    # day's daylight, but not civil twilight, which keeps to its side
    sunrise = ev["sunrise"] if ev["sunrise"] is not None and ev["sunrise"] <= noon else None
    sunset = ev["sunset"] if ev["sunset"] is not None and ev["sunset"] >= noon else None
    crossings = (
        (-18.0, ev["astro_begin"], ev["astro_end"], "astronomical_dawn", "astronomical_dusk"),
        (-12.0, ev["nautical_begin"], ev["nautical_end"], "nautical_dawn", "nautical_dusk"),
        (-6.0, ev["civil_begin"], ev["civil_end"], "civil_dawn", "civil_dusk"),
        # The horizon, as the observer's height lowers it
        (-ev["dip"], sunrise, sunset, "sunrise", "sunset"),
    )

    spans: dict[str, Span | None] = {}
    for i, band in enumerate(("astronomical", "nautical", "civil")):
        low_alt, low_rise, low_set, low_dawn, low_dusk = crossings[i]
        high_alt, high_rise, high_set, high_dawn, high_dusk = crossings[i + 1]
        # A half-day that crosses neither altitude has the sun inside the band throughout, or never.
        # The halves are separate: the day a polar day or night starts or ends, only one crosses.
        in_band = ev["midnight_elevation"] > low_alt and ev["noon_elevation"] < high_alt
        if low_rise is None and high_rise is None:
            spans[f"morning_{band}"] = (noon - 43200, noon, "solar_midnight", "solar_noon") if in_band else None
        else:
            spans[f"morning_{band}"] = (
                low_rise if low_rise is not None else noon - 43200,
                high_rise if high_rise is not None else noon,
                "solar_midnight" if low_rise is None else low_dawn,
                "solar_noon" if high_rise is None else high_dawn,
            )
        if high_set is None and low_set is None:
            spans[f"evening_{band}"] = (noon, noon + 43200, "solar_noon", "solar_midnight") if in_band else None
        else:
            spans[f"evening_{band}"] = (
                high_set if high_set is not None else noon,
                low_set if low_set is not None else noon + 43200,
                "solar_noon" if high_set is None else high_dusk,
                "solar_midnight" if low_set is None else low_dusk,
            )

    daylight: Span | None = None
    if ev["sunrise"] is not None or ev["sunset"] is not None:
        # Without a sunrise (or a sunset) the sun is up from (or until) solar midnight
        daylight = (
            ev["sunrise"] if ev["sunrise"] is not None else noon - 43200,
            ev["sunset"] if ev["sunset"] is not None else noon + 43200,
            "sunrise" if ev["sunrise"] is not None else "solar_midnight",
            "sunset" if ev["sunset"] is not None else "solar_midnight",
        )
    elif ev["polar"] == "day":
        daylight = (noon - 43200, noon + 43200, "solar_midnight", "solar_midnight")

    def bounded(start: int | None, end: int | None, start_name: str, end_name: str) -> Span | None:
        return (start, end, start_name, end_name) if start is not None and end is not None else None

    # Night runs from sunset to the next sunrise. Without a sunset (polar night) solar noon stands in,
    # so nights join up in polar night as days do under the midnight sun.
    def sunless(e: dict) -> bool:
        return e["polar"] == "night"

    night = bounded(
        ev["sunset"] if ev["sunset"] is not None else (noon if sunless(ev) else None),
        nxt["sunrise"] if nxt["sunrise"] is not None else (nxt["solar_noon"] if sunless(nxt) else None),
        "sunset" if ev["sunset"] is not None else "solar_noon",
        "sunrise" if nxt["sunrise"] is not None else "solar_noon",
    )

    # The dark sky, astronomical night, runs from astronomical dusk to the next astronomical dawn.
    # On a day the sun stays more than 18° below the horizon, solar noon stands in the same way.
    def all_dark(e: dict) -> bool:
        return e["astro_begin"] is None and e["noon_elevation"] < -18

    dark = bounded(
        ev["astro_end"] if ev["astro_end"] is not None else (noon if all_dark(ev) else None),
        nxt["astro_begin"] if nxt["astro_begin"] is not None else (nxt["solar_noon"] if all_dark(nxt) else None),
        "astronomical_dusk" if ev["astro_end"] is not None else "solar_noon",
        "astronomical_dawn" if nxt["astro_begin"] is not None else "solar_noon",
    )
    spans["daylight"] = daylight
    spans["night"] = night
    spans["dark"] = dark
    return spans


def span_length(span: Span) -> int:
    """A period's length in seconds. One that runs around the clock, solar noon to solar noon or solar
    midnight to solar midnight, counts as 24 hours, as daylight under the midnight sun does: solar days
    run up to half a minute long or short, which would show as 23h 59m or 24h 01m."""
    if span[2] == span[3] and span[2] in ("solar_noon", "solar_midnight"):
        return 86400
    return span[1] - span[0]


def light_of(kind: str) -> str:
    """The kind of light of a period kind: "daylight", or "night" for the twilights and the dark sky."""
    return "daylight" if kind == "daylight" else "night"


def day_timeline(day: LocalDate, place: Place) -> dict:
    """A local date from midnight to midnight, as the periods the sun goes through.

    "segments" lists (start, end, kind) in time order, without gaps, from the date's midnight to
    the next; "seconds" totals them by kind of light, "length" is the date's (23 or 25 hours across
    a DST change), and "percent" gives the totals as whole_percentages() of it. The periods come from the solar
    days before, of and after the date, since a clock day straddles two.
    """
    start = day.set_time(0, 0).ts
    end = day.add_days(1).set_time(0, 0).ts
    events = [sun_events(day.add_days(i), place) for i in range(-1, 3)]
    pieces = []
    for ev, nxt in pairwise(events):
        for key, span in solar_spans(ev, nxt).items():
            if key in PERIOD_KINDS and span is not None and span[1] > start and span[0] < end:
                pieces.append((max(span[0], start), min(span[1], end), PERIOD_KINDS[key]))
    pieces.sort()

    # Solar midnight stands in for a boundary the sun doesn't cross, and it drifts by seconds from
    # one solar day to the next: close those gaps and overlaps so the segments tile the date
    segments: list[list] = []
    for piece_start, piece_end, kind in pieces:
        if segments and piece_end <= segments[-1][1]:
            continue
        if segments:
            piece_start = segments[-1][1]
        if segments and segments[-1][2] == kind:
            segments[-1][1] = piece_end
        else:
            segments.append([piece_start, piece_end, kind])
    if not segments:
        segments = [[start, end, "dark"]]
    segments[0][0] = start
    segments[-1][1] = end

    seconds = dict.fromkeys(LIGHTS, 0)
    for seg_start, seg_end, kind in segments:
        seconds[light_of(kind)] += seg_end - seg_start
    return {
        "segments": [tuple(s) for s in segments],
        "seconds": seconds,
        "length": end - start,
        "percent": whole_percentages(seconds),
    }


def whole_percentages(parts: dict[str, int]) -> dict[str, int]:
    """Parts as whole percentages of their sum that add up to 100.

    Each rounds down, then the largest remainders round up, so a share stays within a point of its
    exact value (9h 01m of 24 hours, 37.6%, may read 37%). The 📊 block and the titles show these
    same numbers, so every share of a date agrees and the three make 100.
    """
    total = sum(parts.values())
    exact = {key: 100 * value / total for key, value in parts.items()}
    result = {key: int(value) for key, value in exact.items()}
    # A stable sort: equal remainders round up in the order given, brightest light first
    for key in sorted(parts, key=lambda k: exact[k] - result[k], reverse=True)[: 100 - sum(result.values())]:
        result[key] += 1
    return result
