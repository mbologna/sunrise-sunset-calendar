"""The JSON endpoint: the sun and the moon at a moment, and the local date's events, hours and lengths, for a place."""

from __future__ import annotations

from datetime import datetime, tzinfo

from . import cache
from .astronomy import (
    moon_phase,
    moon_position,
    moon_rise_set,
    sun_events,
    sun_position,
)
from .clock import LocalDate, use_zone, zone
from .numbers import round_int
from .periods import day_timeline, solar_spans, span_length
from .place import Place
from .year import year_summary

# The day's sun events in time order, by their name in the JSON. A period's name in "period" and in
# "timeline" is the one periods.PERIOD_KINDS gives.
_SUN_EVENTS = {
    "astronomical_dawn": "astro_begin",
    "nautical_dawn": "nautical_begin",
    "civil_dawn": "civil_begin",
    "sunrise": "sunrise",
    "solar_noon": "solar_noon",
    "sunset": "sunset",
    "civil_dusk": "civil_end",
    "nautical_dusk": "nautical_end",
    "astronomical_dusk": "astro_end",
}
# Where the sun is, by the lowest altitude of its centre in each period; daylight down to the horizon
_PERIODS = (
    (-6.0, "civil_twilight"),
    (-12.0, "nautical_twilight"),
    (-18.0, "astronomical_twilight"),
)


def _period(altitude: float, place: Place) -> str:
    if altitude > place.horizon:
        return "daylight"
    return next((name for floor, name in _PERIODS if altitude > floor), "dark")


def _daylight(place: Place, day: LocalDate, today: dict, yesterday: dict, tz: tzinfo) -> dict:
    """The day's length against yesterday's and among the year's days, as the feed's Daylight reports it.

    Percentages keep two decimals (rounding for display is the client's); null with nothing to compare
    against. In polar years many days tie at 0 or 24 hours: the extremes are the first such days.
    """
    length = round_int(today["daylength_h"] * 3600)
    before = round_int(yesterday["daylength_h"] * 3600)
    year = year_summary(place, day.year, today["utc_offset"])
    lengths = [round_int(d["daylength_h"] * 3600) for d in year["days"]]

    def extreme(pick: list) -> dict:
        return {
            "date": datetime.fromtimestamp(pick[1], tz).date().isoformat(),
            "day_length": round_int(pick[0] * 3600),
        }

    return {
        "seconds": length,
        "vs_yesterday": _change(length, before),
        "year": {
            "shortest": extreme(year["daylight_min"]),
            "longest": extreme(year["daylight_max"]),
            "shorter_days": sum(1 for other in lengths if other < length),
            "days": len(lengths),
        },
    }


def _change(length: int, before: int) -> dict:
    """A length against an earlier one, in seconds and as a percentage of it (null against zero)."""
    return {
        "seconds": length - before,
        "percent": round(100 * (length - before) / before, 2) if before > 0 else None,
    }


def now_json(place: Place, zone_name: str, ts: int) -> dict:
    """The sun and the moon at a Unix time: positions and what comes next, and the local date's events, hours
    and lengths."""
    tz = zone(zone_name)

    def iso(t: int | None) -> str | None:
        return None if t is None else datetime.fromtimestamp(t, tz).isoformat()

    cache.reset()
    with use_zone(zone_name):
        day = LocalDate.from_timestamp(ts, tz).set_time(0, 0)
        yesterday, today, tomorrow = (sun_events(day.add_days(i), place) for i in (-1, 0, 1))
        timeline = day_timeline(day, place)
        spans = solar_spans(today, tomorrow)
        night, dark = spans["night"], spans["dark"]
        last_night = solar_spans(yesterday, today)["night"]
        daylight = _daylight(place, day, today, yesterday, tz)
        phase = moon_phase(ts)
        moon_events = moon_rise_set(ts, ts + 2 * 86400, place)["events"]

    upcoming = sorted(
        (at, name)
        for events in (today, tomorrow)
        for name, field in _SUN_EVENTS.items()
        if (at := events[field]) is not None and at > ts
    )
    sun_alt, sun_az, sun_up = sun_position(ts, place)
    moon_alt, moon_az, moon_up = moon_position(ts, place)
    next_phase = phase["next_phase"]
    tonight = None
    if night is not None:
        seconds = span_length(night)
        tonight = {
            "start": iso(night[0]),
            "end": iso(night[1]),
            "seconds": seconds,
            "vs_last_night": _change(seconds, span_length(last_night)) if last_night is not None else None,
            "dark": {"start": iso(dark[0]), "end": iso(dark[1]), "seconds": span_length(dark)} if dark else None,
        }
    return {
        "at": iso(ts),
        "location": {"lat": place.lat, "lon": place.lon, "elev": place.elev, "zone": zone_name},
        "sun": {
            "altitude": round(sun_alt, 2),
            "azimuth": round(sun_az, 2),
            "up": sun_up,
            "period": _period(sun_alt, place),
            "next": {"event": upcoming[0][1], "at": iso(upcoming[0][0])} if upcoming else None,
        },
        "day": {
            "date": day.wall.date().isoformat(),
            "polar": today["polar"],
            "events": {name: iso(today[field]) for name, field in _SUN_EVENTS.items()},
            "hours": {
                light: {"seconds": seconds, "percent": round(100 * seconds / timeline["length"], 2)}
                for light, seconds in timeline["seconds"].items()
            },
            "timeline": [
                {"period": kind, "start": iso(start), "end": iso(end)} for start, end, kind in timeline["segments"]
            ],
            "daylight": daylight,
            "night": tonight,
        },
        "moon": {
            "altitude": round(moon_alt, 2),
            "azimuth": round(moon_az, 2),
            "up": moon_up,
            "illumination": phase["illumination"],
            "phase": phase["phase_name"],
            "next_phase": {"name": next_phase["name"], "at": iso(next_phase["timestamp"])} if next_phase else None,
            "next_rise": iso(next((at for kind, at in moon_events if kind == "rise"), None)),
            "next_set": iso(next((at for kind, at in moon_events if kind == "set"), None)),
        },
    }
