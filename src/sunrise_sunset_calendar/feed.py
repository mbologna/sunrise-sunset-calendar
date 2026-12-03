"""iCalendar feed generation."""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from . import cache
from .astronomy import lunar_eclipses_between, moon_phase, moon_phases_between, moon_rise_set, sun_events
from .clock import BASIC_DATE, ICAL_UTC, ISO_DATE, LocalDate, format_local_time, format_utc_time, use_zone, zone
from .describe import (
    TWILIGHT_BANDS,
    DayContext,
    build_dawn_supplemental,
    build_dusk_supplemental,
    build_night_schedule,
    day_fact_text,
    daylight_about,
    daylight_details,
    format_light_block,
    grouped_light_periods,
    length_header,
    location_facts,
    lunar_eclipse_text,
    meteorological_fact,
    moon_phase_text,
    night_about,
    night_details,
    photo_groups,
    photo_notes,
    photo_text,
    season_description,
    sun_section,
    twilight_about,
    week_description,
)
from .formatting import format_comparison, format_duration, format_hours_block, moon_phase_emoji
from .ical import Output, ical_duration, ical_event, ical_text_property
from .numbers import format_coordinate, round_int
from .periods import Span, day_timeline, solar_spans, span_length
from .place import Place
from .strings import STRINGS as S
from .year import special_astronomical_events, year_day_facts, year_summary


@dataclass
class Options:
    """What a feed contains: the location, the note, and the subscribed event types."""

    lat: float
    lon: float
    timezone: str
    # Metres above the horizon the observer sees (Place)
    elev: int = 0
    location: str = ""
    description: str = ""
    enabled: dict[str, bool] = field(
        default_factory=lambda: {
            "civil": False,
            "nautical": False,
            "astro": False,
            "daylight": False,
            "moon": False,
            "photo": False,
        }
    )
    past_days: int = 30
    window_days: int = 400
    refresh_seconds: int = 86400
    # Seconds before sunrise and sunset for an alarm; none when None
    sun_alert: int | None = None
    # Seconds from an all-day event's midnight for an alarm (negative: the day before); none when None
    day_alert: int | None = None
    # 'YYYY-MM-DD'; today in the feed's time zone when None
    today: str | None = None
    # Seconds since the epoch for DTSTAMP and "today"; the current time when None
    now: int | None = None

    @property
    def place(self) -> Place:
        return Place(self.lat, self.lon, self.elev)


def generate_calendar(o: Options) -> str:
    """The iCalendar feed: event times in UTC, descriptions in the feed's local time."""
    return render_feed(o).decode("utf-8", "surrogateescape")


def render_feed(o: Options) -> bytes:
    """generate_calendar() as UTF-8 bytes, built without holding the whole feed as text.

    Python stores text with emoji at four bytes a character, so each event
    is encoded as soon as it is written: a year's feed then takes a quarter
    of the memory.
    """
    cache.reset()
    now = int(time.time()) if o.now is None else o.now
    with use_zone(o.timezone):
        return _render(o, now)


@dataclass(frozen=True)
class _Feed:
    """What every event of one feed shares."""

    o: Options
    tz: ZoneInfo
    uid_suffix: str
    dtstamp: str

    def event(
        self, kind: str, day: LocalDate, dates: list[str], summary: str, description: str, alarms: Iterable[int] = ()
    ) -> str:
        """One VEVENT, its UID made of its kind, its date and the place. An all-day event gets the day alert."""
        uid = f"{kind}-{day.format(BASIC_DATE)}-{self.uid_suffix}"
        if self.o.day_alert is not None and dates[0].startswith("DTSTART;VALUE=DATE:"):
            alarms = [*alarms, self.o.day_alert]
        return ical_event(uid, dates, summary, description, self.dtstamp, alarms)

    def sun_alarms(self, c: DayContext, key: str, start: int) -> list[int]:
        """The alarms before sunrise and sunset that the event `key` carries, in seconds from its start.

        Each goes on the twilight nearest it, or else on Daylight, so a sunrise alarms once
        whatever events the feed has.
        """
        if self.o.sun_alert is None:
            return []
        alarms = []
        carriers = c["carriers"]
        for at, carrier in ((c["ev"]["sunrise"], carriers["morning"]), (c["ev"]["sunset"], carriers["evening"])):
            if at is not None and (carrier or "daylight") == key:
                alarms.append(at - self.o.sun_alert - start)
        return alarms


def timed(start: int, end: int) -> list[str]:
    return ["DTSTART:" + format_utc_time(start, ICAL_UTC), "DTEND:" + format_utc_time(end, ICAL_UTC)]


def all_day(day: LocalDate, days: int = 1) -> list[str]:
    return [
        "DTSTART;VALUE=DATE:" + day.format(BASIC_DATE),
        "DTEND;VALUE=DATE:" + day.add_days(days).format(BASIC_DATE),
    ]


def _render(o: Options, now: int) -> bytes:
    tz = zone(o.timezone)
    lat, lon = o.lat, o.lon
    f = _Feed(o, tz, f"{format_coordinate(lat)}-{format_coordinate(lon)}@sun-calendar", format_utc_time(now, ICAL_UTC))
    refresh = ical_duration(o.refresh_seconds)

    today = LocalDate.parse(o.today, tz) if o.today is not None else LocalDate.today(tz, now)
    today_year = year_summary(o.place, today.year, today.set_time(12, 0).offset() / 3600)
    place = (S["place_named"] if o.location != "" else S["place_coordinates"]).format(
        o.location, format_coordinate(lat), format_coordinate(lon)
    )
    if o.elev:
        place = S["place_elevated"].format(place, o.elev)
    calendar_description = " ".join(
        [S["calendar_description_format"].format(place, o.timezone), *location_facts(today_year)]
    )
    name = o.location if o.location != "" else f"{format_coordinate(lat)}, {format_coordinate(lon)}"

    out = Output()
    out.extend(
        [
            f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:{S['calendar_prodid']}\r\nCALSCALE:GREGORIAN\r\nMETHOD:PUBLISH\r\n",
            ical_text_property("X-WR-CALNAME", S["calendar_name_format"].format(name)),
            ical_text_property("X-WR-CALDESC", calendar_description),
            f"X-WR-TIMEZONE:{o.timezone}\r\n",
            f"X-PUBLISHED-TTL:{refresh}\r\nREFRESH-INTERVAL;VALUE=DURATION:{refresh}\r\n",
        ]
    )

    first = today.add_days(-o.past_days)
    last = today.add_days(o.window_days)
    # Equinoxes and solstices by local date, for every year the window touches
    seasons: dict[str, dict] = {}
    for y in range(first.year, last.year + 1):
        for event in special_astronomical_events(y, lat):
            seasons[format_local_time(event["date"], ISO_DATE)] = event
    day_facts: dict[int, dict] = {}

    day = first
    while day.ts <= last.ts:
        c = day_context(o, day)
        if day.year not in day_facts:
            day_facts[day.year] = year_day_facts(c["year"])
        out.extend(week_event(f, day, c))
        out.extend(fact_events(f, day, c, day_facts[day.year], seasons.get(day.format(ISO_DATE))))
        out.extend(moon_events(f, day))
        out.extend(twilight_events(f, day, c))
        out.extend(photo_events(f, day, c))
        out.extend(daylight_event(f, day, c))
        out.extend(night_event(f, day, c))
        day = day.add_days(1)

    out.append("END:VCALENDAR\r\n")
    return b"".join(out.parts)


def day_context(o: Options, day: LocalDate) -> DayContext:
    """One day of the feed, as the event descriptions read it."""
    place, lat, enabled = o.place, o.lat, o.enabled
    ev = sun_events(day, place)
    prev = sun_events(day.add_days(-1), place)
    nxt = sun_events(day.add_days(1), place)
    spans = solar_spans(ev, nxt)
    timeline = day_timeline(day, place)
    daylight_seconds = round_int(ev["daylength_h"] * 3600)

    def clock(ts: int) -> int:
        """The wall clock's time of day, not the seconds since midnight: a DST date has 23 or 25 hours."""
        wall = LocalDate.from_timestamp(ts, day.tz).wall
        return wall.hour * 3600 + wall.minute * 60 + wall.second

    def shift(today: int, yesterday: int) -> int:
        """How far a clock time moved, the short way round midnight: 23:44 to 00:12 is 28 minutes later."""
        return (clock(today) - clock(yesterday) + 43200) % 86400 - 43200

    # Clock time of day, so a sunrise that moves with a DST change reads as it does on the clock
    clock_shifts: tuple[int, int] | tuple[None, None]
    if ev["sunrise"] and ev["sunset"] and prev["sunrise"] and prev["sunset"]:
        clock_shifts = (shift(ev["sunrise"], prev["sunrise"]), shift(ev["sunset"], prev["sunset"]))
    else:
        clock_shifts = (None, None)

    night_seconds = span_length(spans["night"]) if spans["night"] else 0
    last_night_span = solar_spans(prev, ev)["night"]
    last_night = span_length(last_night_span) if last_night_span else None
    moon = moon_phase(ev["solar_noon"] + 43200) | {"lat": lat}
    if spans["night"] is not None:
        moon["night"] = [spans["night"][0], spans["night"][1]]
        moon["rise_set"] = moon_rise_set(spans["night"][0], spans["night"][1], place)
    if spans["dark"] is not None:
        moon["dark"] = [spans["dark"][0], spans["dark"][1]]

    # The twilight nearest to daylight and to night carry those periods' blocks
    # when they aren't events of their own
    def nearest(keys: tuple[str, ...]) -> str | None:
        return next((k for k in keys if enabled[TWILIGHT_BANDS[k]["flag"]] and spans[k] is not None), None)

    no_twilight_events = not (enabled["civil"] or enabled["nautical"] or enabled["astro"])
    return {
        "ev": ev,
        "spans": spans,
        "enabled": enabled,
        "year": year_summary(place, day.year, ev["utc_offset"]),
        "carriers": {
            "morning": nearest(("morning_civil", "morning_nautical", "morning_astronomical")),
            # The night starts at sunset: it goes on the evening twilight nearest it, with the sunset
            "evening": nearest(("evening_civil", "evening_nautical", "evening_astronomical")),
            # The dark sky comes after the evening twilights: it goes on the last of them
            "dark": nearest(("evening_astronomical", "evening_nautical", "evening_civil")),
        },
        # Tomorrow morning's twilights go on tonight's Night when no twilight is an event
        "spans_tomorrow": solar_spans(nxt, sun_events(day.add_days(2), place))
        if enabled["daylight"] and no_twilight_events
        else None,
        "daylight": {
            "seconds": daylight_seconds,
            "change": daylight_seconds - round_int(prev["daylength_h"] * 3600),
            "sunrise_shift": clock_shifts[0],
            "sunset_shift": clock_shifts[1],
        },
        "night": {
            "seconds": night_seconds,
            "comparison": format_comparison(night_seconds - last_night, S["comparisons"]["last_night"], last_night)
            if spans["night"] and last_night is not None
            else None,
            "moon": moon,
        },
        "hours": format_hours_block(timeline, day),
        "shares": timeline["percent"],
    }


def week_event(f: _Feed, day: LocalDate, c: DayContext) -> list[str]:
    """The weekly summary: an all-day event from Sunday through Saturday."""
    if not (f.o.enabled["daylight"] and day.wall.weekday() == 6):
        return []
    summary, desc = week_description(day, c["ev"], f.o.place)
    return [f.event("week", day, all_day(day, 7), summary, desc)]


def fact_events(
    f: _Feed, day: LocalDate, c: DayContext, facts: dict[str, list[dict]], season: dict | None
) -> list[str]:
    """Days when something changes, a meteorological season begins, or an equinox or solstice falls: all day,
    so they show without opening anything. An equinox or solstice gives its exact moment in the description."""
    events = []
    for fact in facts.get(day.format(ISO_DATE), []):
        title, text = day_fact_text(fact, c["ev"], c["year"])
        events.append(f.event(fact["kind"].replace("_", "-"), day, all_day(day), title, text))
    meteorological = meteorological_fact(day, f.o.lat)
    if meteorological is not None:
        name, title, text = meteorological
        events.append(f.event(f"meteorological-{name}", day, all_day(day), title, text))
    if season:
        events.append(
            f.event(
                season["season"].replace("_", "-"),
                day,
                all_day(day),
                S["seasons"][season["season"]]["title"],
                season_description(season, c["ev"], c["year"], f.o.lat),
            )
        )
    return events


def moon_events(f: _Feed, day: LocalDate) -> list[str]:
    """The moon's principal phases, and the lunar eclipses the place can see, all day on their local date."""
    if not f.o.enabled.get("moon"):
        return []
    events = []
    place, start, stop = f.o.place, day.ts, day.add_days(1).ts
    for phase in moon_phases_between(start, stop):
        title, text = moon_phase_text(phase, day, place)
        events.append(f.event(phase["name"].lower().replace(" ", "-"), day, all_day(day), title, text))
    for eclipse in lunar_eclipses_between(start, stop):
        seen = lunar_eclipse_text(eclipse, place)
        if seen is not None:
            events.append(f.event(f"{eclipse['kind'].lower()}-lunar-eclipse", day, all_day(day), *seen))
    return events


def twilight_events(f: _Feed, day: LocalDate, c: DayContext) -> list[str]:
    """The subscribed twilights. The schedule first, then the sun, the period it leads to, and the
    explanation. Without a Daylight event, the twilight nearest sunrise or sunset says how
    that moved."""
    events = []
    enabled = f.o.enabled
    for key, band in TWILIGHT_BANDS.items():
        span: Span | None = c["spans"][key]
        if not enabled[band["flag"]] or span is None:
            continue
        schedule, period = build_dawn_supplemental(c, key) if band["morning"] else build_dusk_supplemental(c, key)
        sun = ""
        if not enabled["daylight"]:
            if key == c["carriers"]["morning"]:
                sun = sun_section(c, "morning")
            elif key == c["carriers"]["evening"]:
                sun = sun_section(c, "evening")
        light = any(photo_notes(c["ev"], photo_groups(c, key)).values())
        about = twilight_about(key, span, c["ev"], light)
        desc = "\n\n".join(part for part in [schedule, sun, period, about] if part)
        alarms = f.sun_alarms(c, key, span[0])
        events.append(f.event(band["uid"], day, timed(span[0], span[1]), S["summaries"][key], desc, alarms))
    return events


def photo_events(f: _Feed, day: LocalDate, c: DayContext) -> list[str]:
    """Golden and blue hours, morning and evening. Where solar midnight bounds one it stands in for the
    missing end, and a day golden from start to finish gets an all-day event."""
    if not f.o.enabled.get("photo"):
        return []
    events = []
    noon = c["ev"]["solar_noon"]
    for group, kind, start, end in grouped_light_periods(c["ev"]):
        title, text = photo_text(group, kind, start, end, c["ev"], f.o.place, c["night"]["moon"]["phase_name"])
        if start is None and end is None:
            dates = all_day(day)
        else:
            dates = timed(noon - 43200 if start is None else start, noon + 43200 if end is None else end)
        events.append(f.event(f"{kind}-hour" if group == "midday" else f"{group}-{kind}-hour", day, dates, title, text))
    return events


def _custom_note(o: Options) -> str:
    return "\n\n" + o.description if o.description != "" else ""


def daylight_event(f: _Feed, day: LocalDate, c: DayContext) -> list[str]:
    """Daylight, sunrise to sunset. The twilights come after sunset, so the Night lists them."""
    o, span = f.o, c["spans"]["daylight"]
    if not o.enabled["daylight"] or span is None:
        return []
    # Blue and golden hour as events of their own aren't listed again
    photo = bool(o.enabled.get("photo"))
    parts = [
        c["hours"],
        sun_section(c, "day"),
        length_header("day", span) + "\n" + daylight_details(c).rstrip(),
        "" if photo else format_light_block(c["ev"]),
        daylight_about(c["ev"], o.elev, photo),
    ]
    desc = "\n\n".join(part for part in parts if part) + _custom_note(o)
    summary = S["summaries"]["daylight"].format(
        format_duration(c["daylight"]["seconds"]), f"{c['shares']['daylight']}%"
    )
    return [f.event("daylight", day, timed(span[0], span[1]), summary, desc, f.sun_alarms(c, "daylight", span[0]))]


def night_event(f: _Feed, day: LocalDate, c: DayContext) -> list[str]:
    """Night, sunset to the next sunrise: it holds this evening's twilights, the dark sky and tomorrow
    morning's twilights."""
    o, span = f.o, c["spans"]["night"]
    if not o.enabled["daylight"] or span is None:
        return []
    parts = [
        c["hours"],
        night_details(c, length_header("night", span)).rstrip(),
        build_night_schedule(c),
        night_about(),
    ]
    desc = "\n\n".join(part for part in parts if part) + _custom_note(o)
    summary = S["summaries"]["night"].format(
        moon_phase_emoji(c["night"]["moon"]["phase_name"], o.lat),
        format_duration(c["night"]["seconds"]),
        f"{c['shares']['night']}%",
    )
    return [f.event("night", day, timed(span[0], span[1]), summary, desc)]
