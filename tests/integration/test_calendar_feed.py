"""End-to-end tests of generate_calendar() output."""

from __future__ import annotations

import dataclasses
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from sunrise_sunset_calendar import clock
from sunrise_sunset_calendar.feed import Options, generate_calendar
from sunrise_sunset_calendar.formatting import format_duration
from sunrise_sunset_calendar.numbers import round_int
from sunrise_sunset_calendar.place import Place
from sunrise_sunset_calendar.year import year_summary
from tests.helpers import date_sun_info_sunrise, ical_timestamp

ALL_TYPES = {"civil": True, "nautical": True, "astro": True, "daylight": True}

DEFAULTS = Options(
    lat=41.9028,
    lon=12.4964,
    timezone="Europe/Rome",
    location="Rome",
    description="",
    enabled=ALL_TYPES,
    past_days=0,
    window_days=365,
    refresh_seconds=86400,
    today="2026-10-15",
)

# The whitespace trimmed around event text
_TRIM = " \t\n\r\0\x0b"


def feed(**overrides: Any) -> str:
    """The feed for the default options, with overrides replacing them."""
    return generate_calendar(dataclasses.replace(DEFAULTS, **overrides))


def events(ics: str) -> list[dict[str, str]]:
    """Parse VEVENTs into property maps (unfolded, keyed by name without parameters)."""
    unfolded = ics.replace("\r\n ", "")
    blocks = re.findall(r"BEGIN:VEVENT\r\n(.*?)END:VEVENT", unfolded, re.S)

    parsed = []
    for block in blocks:
        props = {}
        for line in block.strip(_TRIM).split("\r\n"):
            name, value = line.split(":", 1)
            props[name.split(";")[0]] = value
        parsed.append(props)
    return parsed


def events_of_type(ics: str, prefix: str) -> list[dict[str, str]]:
    """Events whose UID starts with the prefix."""
    return [e for e in events(ics) if e["UID"].startswith(prefix + "-")]


def text(event: dict[str, str]) -> str:
    """An event's description as plain text, with the iCalendar escapes undone."""
    result = event["DESCRIPTION"]
    for escaped, plain in (("\\n", "\n"), ("\\,", ","), ("\\;", ";"), ("\\\\", "\\")):
        result = result.replace(escaped, plain)
    return result


def is_valid_utf8(line: str) -> bool:
    """mb_check_encoding($line, 'UTF-8'): no undecodable bytes (surrogate escapes) in the line."""
    try:
        line.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def local_time(value: str, zone: str, fmt: str) -> str:
    """An iCalendar UTC date-time in a time zone, through a date template."""
    return clock.format_datetime(datetime.fromtimestamp(ical_timestamp(value), clock.zone(zone)), fmt)


def test_feed_is_well_formed() -> None:
    ics = feed(location="Città di Roma, Lazio; Italia")

    assert ics.startswith("BEGIN:VCALENDAR\r\n")
    assert ics.endswith("END:VCALENDAR\r\n")
    assert re.search(r"(?<!\r)\n", ics) is None, "Every line ends with CRLF"

    for line in ics.split("\r\n"):
        assert len(line.encode("utf-8", "surrogateescape")) <= 75, f"Line exceeds 75 octets: {line}"
        assert is_valid_utf8(line), "Folding must not split UTF-8 characters"

    parsed = events(ics)
    assert len(parsed) == ics.count("BEGIN:VEVENT")
    uids = [e["UID"] for e in parsed]
    assert len(set(uids)) == len(uids), "UIDs are unique"


def test_calendar_name_is_escaped() -> None:
    ics = feed(location="Foo, Bar; Baz").replace("\r\n ", "")

    assert r"X-WR-CALNAME:🌅 Foo\, Bar\; Baz – Sun & Twilight" in ics


def test_every_event_ends_after_it_starts() -> None:
    for lat, lon, zone in [
        (41.9028, 12.4964, "Europe/Rome"),
        (69.65, 18.96, "Europe/Oslo"),
        (-77.85, 166.67, "Antarctica/McMurdo"),
    ]:
        ics = feed(lat=lat, lon=lon, timezone=zone)
        for event in events(ics):
            assert event["DTEND"] > event["DTSTART"], f"{zone}: {event['UID']}"


@pytest.mark.parametrize(
    ("lat", "lon", "zone"),
    [
        pytest.param(41.9028, 12.4964, "Europe/Rome", id="Rome"),
        pytest.param(40.7128, -74.0060, "America/New_York", id="New York"),
        pytest.param(-33.8688, 151.2093, "Australia/Sydney", id="Sydney"),
    ],
)
def test_daylight_starts_at_sunrise_across_dst_changes(lat: float, lon: float, zone: str) -> None:
    """Sunrise must track the zone's real UTC offset on each date, not the offset
    on the day the feed was generated. Cross-check against an independent solar
    model (Paul Schlyter's sunriset, in tests/helpers.py).
    """
    ics = feed(lat=lat, lon=lon, timezone=zone)
    tz = clock.zone(zone)

    daylight = events_of_type(ics, "daylight")
    assert len(daylight) == 366

    for event in daylight:
        ymd = event["UID"][9:17]
        date = datetime(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]), 12, 0, tzinfo=tz)
        expected = date_sun_info_sunrise(int(date.timestamp()), lat, lon)
        actual = ical_timestamp(event["DTSTART"])

        assert abs(expected - actual) <= 120, f"Sunrise on {date:%Y-%m-%d} in {zone}"


def test_equinoxes_and_solstices_for_every_year_in_window() -> None:
    ics = feed(past_days=280, window_days=450)

    special = [
        e["DTSTART"] + " " + e["SUMMARY"]
        for e in events(ics)
        if re.search(r"^(spring|autumn)-equinox-|^(summer|winter)-solstice-", e["UID"])
    ]

    assert special == [
        "20260320 🌱 Spring equinox",
        "20260621 ☀️ Summer solstice",
        "20260923 🍂 Autumn equinox",
        "20261221 ❄️ Winter solstice",
        "20270320 🌱 Spring equinox",
        "20270621 ☀️ Summer solstice",
        "20270923 🍂 Autumn equinox",
        "20271222 ❄️ Winter solstice",
    ]


def test_polar_night_has_midday_twilight_and_no_daylight() -> None:
    ics = feed(lat=69.65, lon=18.96, timezone="Europe/Oslo", today="2026-12-21", window_days=0)

    assert events_of_type(ics, "daylight") == []

    # The sun peaks inside civil twilight, so morning twilight runs up to solar noon and evening starts there
    dawn = events_of_type(ics, "morning-civil-twilight")[0]
    dusk = events_of_type(ics, "evening-civil-twilight")[0]
    assert dawn["DTEND"] == dusk["DTSTART"]
    assert (
        r"Polar night: today the sun climbs from 6° below the horizon to 3° below at solar noon\, its highest today."
        in dawn["DESCRIPTION"]
    )
    assert "to sunrise" not in dawn["DESCRIPTION"]
    # Every morning twilight, up to noon: no sunrise to end at; the sun's path goes in About
    assert re.search(
        r"🌌 Astronomical\n.+\n\S+ ⚓ Nautical\n.+\n👉 \S+ 🌅 Civil\n.+\n\nℹ️ About\nPolar night: ", text(dawn)
    )
    assert (
        r"Polar night: today the sun sinks from 3° below the horizon at solar noon\, its highest today\, to 6° below."
        in dusk["DESCRIPTION"]
    )
    assert re.search(r"🕒 This evening\n👉 \S+ 🌇 Civil\n.+\n\S+ ⚓ Nautical\n.+\n\S+ 🌌 Astronomical\n", text(dusk))

    solstice = events_of_type(ics, "winter-solstice")[0]
    assert "The sun stays 3° below the horizon even at noon." in solstice["DESCRIPTION"]


def test_midnight_sun_has_all_day_daylight_and_no_twilight() -> None:
    ics = feed(lat=69.65, lon=18.96, timezone="Europe/Oslo", today="2027-06-21", window_days=0)

    daylight = events_of_type(ics, "daylight")[0]
    length = ical_timestamp(daylight["DTEND"]) - ical_timestamp(daylight["DTSTART"])
    assert length == 86400
    assert r"\n\n🔆 Daylight\nMidnight sun: the sun doesn't set today." in daylight["DESCRIPTION"]
    assert "of the year" not in daylight["DESCRIPTION"], "No rank among tied 24-hour days"

    types = [
        "morning-civil-twilight",
        "morning-nautical-twilight",
        "morning-astronomical-twilight",
        "evening-civil-twilight",
        "evening-nautical-twilight",
        "evening-astronomical-twilight",
        "night",
    ]
    for kind in types:
        assert events_of_type(ics, kind) == [], f"No {kind} under the midnight sun"


def test_white_night_twilight_runs_through_solar_midnight() -> None:
    # Stockholm in June: the sun dips below the horizon but never below -12°
    ics = feed(lat=59.33, lon=18.07, timezone="Europe/Stockholm", today="2027-06-21", window_days=1)

    dusk = events_of_type(ics, "evening-nautical-twilight")[0]
    next_dawn = events_of_type(ics, "morning-nautical-twilight")[1]
    assert abs(ical_timestamp(dusk["DTEND"]) - ical_timestamp(next_dawn["DTSTART"])) <= 120
    assert events_of_type(ics, "evening-astronomical-twilight") == []
    # The sun sets, so there is a night, but it never gets fully dark
    night = events_of_type(ics, "night")[0]
    assert "✨ Dark sky" not in text(night) and "Moonless" not in text(night)

    # The schedule stops at the twilight; About says the sun turns at solar midnight
    assert re.search(r"☀️ Sunset\n\S+ 🌇 Civil\n.+\n👉 \S+ ⚓ Nautical\n(?:\u00a0\u00a0.+\n)+\nℹ️ About\n", text(dusk))
    assert (
        r"Today the sun sinks from 6° below the horizon to 7° below at solar midnight\, its lowest tonight."
        in dusk["DESCRIPTION"]
    )
    assert "from 6° to 12° below" not in dusk["DESCRIPTION"]
    assert "Today the sun climbs from 7° below the horizon at solar midnight" in next_dawn["DESCRIPTION"]
    assert "the sun never gets 18° below the horizon" in ics.replace("\r\n ", "")


def test_southern_hemisphere_shortest_day_is_in_june() -> None:
    ics = feed(lat=-33.8688, lon=151.2093, timezone="Australia/Sydney", window_days=0)

    daylight = text(events_of_type(ics, "daylight")[0])
    assert re.search(r"^Shortest Jun 2\d: \+.+\nLongest Dec 2\d: −", daylight, re.M)


def test_night_duration_matches_event_span() -> None:
    night = events_of_type(feed(window_days=0), "night")[0]
    minutes = round_int((ical_timestamp(night["DTEND"]) - ical_timestamp(night["DTSTART"])) / 60)

    assert f" {format_duration(minutes * 60)} night (" in night["SUMMARY"]


def test_a_twilight_schedule_lists_the_other_twilights() -> None:
    ics = feed(window_days=0, enabled={"civil": True, "nautical": False, "astro": False, "daylight": False})
    dawn = text(events_of_type(ics, "morning-civil-twilight")[0])

    # Time first, in order, each twilight with a note, then the daylight under its own header
    assert re.search(
        r"^\d\d:\d\d–\d\d:\d\d 🌌 Astronomical\n\u00a0\u00a0Full dark gives way to a faint glow$", dawn, re.M
    )
    assert re.search(r"^\d\d:\d\d–\d\d:\d\d ⚓ Nautical\n\u00a0\u00a0Horizon appears as stars fade$", dawn, re.M)
    assert re.search(
        r"\n\n🔆 Daylight \d\d:\d\d–\d\d:\d\d\n\d+m \d\ds shorter than yesterday \(−0\.\d%\)\nYear: ",
        dawn,
    )
    # The event itself, marked, with how it changes the sky and where its light is, then the sunrise
    assert re.search(
        r"^👉 (\d\d:\d\d)–(\d\d:\d\d) 🌅 Civil\n\u00a0\u00a0No lamps needed from first light\n"
        r"\u00a0\u00a0Light grows in the [NESW]+ \(\d+°\)\n(?:.+\n)*\2 ☀️ Sunrise$",
        dawn,
        re.M,
    )
    assert events_of_type(ics, "daylight") == []


def test_a_twilight_schedule_lists_the_event_itself_and_the_sun_crossing() -> None:
    astro_only = {"civil": False, "nautical": False, "astro": True, "daylight": False}
    ics = feed(today="2026-12-01", window_days=0, enabled=astro_only)
    dawn = text(events_of_type(ics, "morning-astronomical-twilight")[0])
    dusk = text(events_of_type(ics, "evening-astronomical-twilight")[0])
    assert re.search(
        r"🕒 This morning\n👉 \d\d:\d\d–\d\d:\d\d 🌌 Astronomical\n\u00a0\u00a0Full dark gives way to a faint glow\n"
        r"\u00a0\u00a0Light grows in the ESE \(\d+°\)\n(?:.+\n)+\d\d:\d\d ☀️ Sunrise\n",
        dawn,
    ), "Its own entry opens the morning, the sunrise follows the morning's light"
    assert re.search(
        r"🕒 This evening\n(?:.+\n)*\d\d:\d\d ☀️ Sunset\n(?:.+\n)+👉 \d\d:\d\d–\d\d:\d\d 🌌 Astronomical\n"
        r"\u00a0\u00a0The last glow fades to full dark\n\u00a0\u00a0Light lingers in the WSW \(\d+°\)\n",
        dusk,
    )


def test_own_entry_points_to_the_light_only_with_a_sun_crossing() -> None:
    tromso = {"lat": 69.65, "lon": 18.96, "timezone": "Europe/Oslo", "window_days": 0}
    civil_only = {"civil": True, "nautical": False, "astro": False, "daylight": False}
    # Polar night: no sunrise to look towards or to end at, so golden hour goes with civil twilight too
    dawn = text(events_of_type(feed(today="2026-12-15", enabled=civil_only, **tromso), "morning-civil-twilight")[0])
    assert re.search(
        r"^👉 \d\d:\d\d–11:39 🌅 Civil\n\u00a0\u00a0No lamps needed from first light\n"
        r"\u00a0\u00a0📷 Blue hour \d\d:\d\d–(\d\d:\d\d)\n\u00a0\u00a0📷 Golden hour \1–\d\d:\d\d\n\n",
        dawn,
        re.M,
    )
    assert "☀️ Sunrise" not in dawn
    # A white night: the sun sets, but solar midnight comes before last light
    dusk = text(events_of_type(feed(today="2026-05-05", enabled=civil_only, **tromso), "evening-civil-twilight")[0])
    assert (
        # Golden hour lasts through solar midnight: the sun never gets 4° down
        "22:28 ☀️ Sunset\n\u00a0\u00a0📷 Golden hour from 20:35\n👉 22:28–00:40 🌇 Civil\n\u00a0\u00a0Enough light without lamps\n"
        "\u00a0\u00a0Light lingers in the NNW (329°)\n\n"
    ) in dusk


def test_day_and_night_say_when_they_run() -> None:
    civil_only = {"civil": True, "nautical": False, "astro": False, "daylight": False}
    ics = feed(lat=45.6894, lon=9.56, today="2026-12-01", window_days=0, enabled=civil_only)
    assert "\n🔆 Daylight 07:41–16:39\n" in text(events_of_type(ics, "morning-civil-twilight")[0])
    assert "\n🌙 Night 16:39–07:43\n" in text(events_of_type(ics, "evening-civil-twilight")[0])
    # Polar night runs round the clock: no times; on the eve, solar noon ends it
    tromso = {"lat": 69.65, "lon": 18.96, "timezone": "Europe/Oslo", "window_days": 0}
    polar = text(events_of_type(feed(today="2026-12-15", **tromso), "night")[0])
    assert "\n🌙 Night\nPolar night: " in polar
    eve = text(events_of_type(feed(today="2026-11-27", **tromso), "night")[0])
    assert re.search(r"\n🌙 Night 11:41–11:\d\d\nThe sun stays below the horizon all day tomorrow", eve)


def test_daylight_only_calendar_still_lists_every_twilight() -> None:
    ics = feed(window_days=1, enabled={"civil": False, "nautical": False, "astro": False, "daylight": True})
    daylight_event = events_of_type(ics, "daylight")[0]
    night_event = events_of_type(ics, "night")[0]
    daylight = text(daylight_event)
    night = text(night_event)

    # The night runs from sunset to sunrise and lists everything in it: this evening's twilights, the
    # dark sky, then tomorrow morning's twilights, from its start to its end
    hhmm = "{hour:02d}:{minute:02d}"
    starts = local_time(night_event["DTSTART"], "Europe/Rome", hhmm)
    ends = local_time(night_event["DTEND"], "Europe/Rome", hhmm)
    assert re.search(
        rf"🕒 Tonight\n{starts}–\S+ 🌇 Civil\n\u00a0\u00a0No lamps needed until last light\n\S+ ⚓ Nautical\n.+\n"
        r"\S+ 🌌 Astronomical\n.+\n\S+ ✨ Dark sky\n.+\n\S+ 🌌 Astronomical\n.+\n\S+ ⚓ Nautical\n.+\n"
        rf"\S+–{ends} 🌅 Civil\n\u00a0\u00a0No lamps needed from first light",
        night,
    )
    assert "🕒" not in daylight, "Daylight ends at sunset, where the night's twilights begin"

    # With civil twilight subscribed, its events carry the twilights; the night keeps the dark sky
    with_civil = feed(window_days=0, enabled={"civil": True, "nautical": False, "astro": False, "daylight": True})
    night = text(events_of_type(with_civil, "night")[0])
    assert "✨ Dark sky" in night and "Civil" not in night and "Nautical" not in night


def test_polar_night_carries_twilights_on_the_night() -> None:
    ics = feed(
        lat=69.65,
        lon=18.96,
        timezone="Europe/Oslo",
        today="2026-12-21",
        window_days=0,
        enabled={"civil": False, "nautical": False, "astro": False, "daylight": True},
    )
    night = text(events_of_type(ics, "night")[0])

    # No Daylight event: the Night, from solar noon to solar noon, lists the day's evening twilights,
    # the dark sky, then tomorrow morning's twilights
    assert re.search(r"🕒 Tonight\n\S+ 🌇 Civil\n.+ ✨ Dark sky\n.+ 🌅 Civil\n", night, re.S)


def test_week_summary_on_sundays_only() -> None:
    summaries = events_of_type(feed(window_days=13), "week")

    assert len(summaries) == 2
    for summary in summaries:
        # All-day from Sunday through Saturday: DTEND is the following Sunday
        start = datetime.fromtimestamp(ical_timestamp(summary["DTSTART"]), UTC)
        assert start.weekday() == 6, "Weeks start on Sunday"
        assert clock.format_datetime(start + timedelta(days=7), clock.BASIC_DATE) == summary["DTEND"]
    assert re.search(r"^📉 \d+m less daylight this week$", summaries[0]["SUMMARY"]), "Days shorten in October"
    # The sections the other events use: the sun, the daylight with its change, the moon
    assert re.search(
        r"^Sunday → Saturday\n\n☀️ Sun\nSunrise \d\d:\d\d → \d\d:\d\d\nSunset \d\d:\d\d → \d\d:\d\d\n\n"
        r"🔆 Day length\n\d+h \d\dm → \d+h \d\dm \(−\d\.\d%\)\n\n\S+ Moon\n",
        text(summaries[0]),
    )


def test_descriptions_dont_repeat_the_event_times_or_name_instants() -> None:
    timed = [e for e in events(feed(window_days=6)) if "T" in e["DTSTART"]]

    assert timed
    for event in timed:
        assert not re.search(r"\bFrom \d", event["DESCRIPTION"]), event["UID"]
        assert not re.search(r"\b(civil|nautical|astronomical) (dawn|dusk)\b", event["DESCRIPTION"], re.I), event["UID"]


def test_daylight_shows_change_and_place_in_the_year() -> None:
    description = text(events_of_type(feed(today="2026-11-15", window_days=0), "daylight")[0])

    # The date's hours, then what the sun does, then what changed since yesterday and where the day
    # sits in the year
    assert description.startswith("📊 24 hours, midnight to midnight\n")
    assert (
        "\n\n☀️ Sun\n"
        "Sunrise 06:59, 1m 13s later\n"
        "Noon 11:54, 30° high\n"
        "Sunset 16:49, 53s earlier\n\n"
        "🔆 Daylight 06:59–16:49\n"
        "2m 07s shorter than yesterday (−0.4%)\n"
        "Year: 9h 08m –●–––––––– 15h 14m\n"
        "Shortest Dec 21: +42m (+7.7%)\n"
        "Longest Jun 21: −5h 24m (−35%)\n"
        "Longer than 72 of 365 days (20%)\n\n"
    ) in description
    assert "📅" not in description


def test_civil_twilight_runs_from_first_light_and_to_last_light() -> None:
    """First and last light as weather apps use the terms: the start of morning and the end of evening
    civil twilight, with the sun 6° below the horizon."""
    ics = feed(today="2026-11-15", window_days=0)

    # Every twilight event's own entry says how it changes the sky; the civil ones name first and last light
    notes = {
        "morning-astronomical-twilight": "Full dark gives way to a faint glow",
        "morning-nautical-twilight": "Horizon appears as stars fade",
        "morning-civil-twilight": "No lamps needed from first light",
        "evening-civil-twilight": "No lamps needed until last light",
        "evening-nautical-twilight": "Horizon fades as more stars appear",
        "evening-astronomical-twilight": "The last glow fades to full dark",
    }
    for kind, line in notes.items():
        assert re.search(rf"^👉 .+\n\u00a0\u00a0{line}\n", text(events_of_type(ics, kind)[0]), re.M), kind
    assert "first light" not in text(events_of_type(ics, "daylight")[0]).lower()
    assert "Weather apps call its start first light." in text(events_of_type(ics, "morning-civil-twilight")[0])
    # Nautical twilight's own entry and About don't call it first light; its schedule lists civil's
    nautical_own = re.search(
        r"^👉 .+\n((?:\u00a0\u00a0.+\n)+)", text(events_of_type(ics, "morning-nautical-twilight")[0]), re.M
    )
    nautical_about = text(events_of_type(ics, "morning-nautical-twilight")[0]).split("ℹ️ About")[1]
    assert nautical_own and "first light" not in (nautical_own[1] + nautical_about).lower()

    # In a schedule, the civil twilight that starts at first light and the one that ends at last light
    first = local_time(
        events_of_type(ics, "morning-civil-twilight")[0]["DTSTART"], "Europe/Rome", "{hour:02d}:{minute:02d}"
    )
    last = local_time(
        events_of_type(ics, "evening-civil-twilight")[0]["DTEND"], "Europe/Rome", "{hour:02d}:{minute:02d}"
    )
    nautical = feed(
        today="2026-11-15", window_days=0, enabled={"civil": False, "nautical": True, "astro": False, "daylight": False}
    )
    dawn = text(events_of_type(nautical, "morning-nautical-twilight")[0])
    assert re.search(rf"^{first}–\d\d:\d\d 🌅 Civil\n\u00a0\u00a0No lamps needed from first light$", dawn, re.M)
    daylight_only = feed(
        today="2026-11-15", window_days=0, enabled={"civil": False, "nautical": False, "astro": False, "daylight": True}
    )
    evening = text(events_of_type(daylight_only, "night")[0])
    assert re.search(rf"^\d\d:\d\d–{last} 🌇 Civil\n\u00a0\u00a0No lamps needed until last light$", evening, re.M)


def test_first_and_last_light_without_astronomical_night() -> None:
    """London in June never gets 18° dark, but civil twilight still starts and ends 6° below."""
    ics = feed(lat=51.5074, lon=-0.1278, timezone="Europe/London", today="2026-06-21", window_days=0)
    dawn = text(events_of_type(ics, "morning-civil-twilight")[0])
    dusk = text(events_of_type(ics, "evening-civil-twilight")[0])
    assert re.search(r"👉 \S+ 🌅 Civil\n\u00a0\u00a0No lamps needed from first light\n", dawn)
    assert re.search(r"👉 \S+ 🌇 Civil\n\u00a0\u00a0No lamps needed until last light\n", dusk)


def test_no_first_or_last_light_when_the_sun_stays_above_6_below() -> None:
    """Murmansk in June: the sun dips below the horizon but not 6° down, so civil twilight runs through
    solar midnight without a first or last light."""
    ics = feed(lat=68.9585, lon=33.0827, timezone="Europe/Moscow", today="2026-07-25", window_days=1)
    dusk = text(events_of_type(ics, "evening-civil-twilight")[0])
    dawn = text(events_of_type(ics, "morning-civil-twilight")[1])
    assert re.search(r"👉 \S+ 🌇 Civil\n\u00a0\u00a0Enough light without lamps\n", dusk)
    assert re.search(r"👉 \S+ 🌅 Civil\n\u00a0\u00a0Enough light without lamps\n", dawn)


def test_no_first_or_last_light_under_the_midnight_sun() -> None:
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-06-21", window_days=0)
    daylight = text(events_of_type(ics, "daylight")[0])
    assert "First light" not in daylight and "Last light" not in daylight


def test_twilights_leave_their_length_to_the_time_slot() -> None:
    """The calendar shows when a twilight starts and ends: no length line, and no lengths in schedules."""
    for enabled in (ALL_TYPES, {"civil": True, "nautical": False, "astro": False, "daylight": False}):
        for event in events(feed(today="2026-11-15", window_days=0, enabled=enabled)):
            if "twilight" in event["UID"]:
                description = text(event)
                assert "Length" not in description, event["UID"]
                assert not re.search(r"^\d\d:\d\d–\d\d:\d\d .+ \(\d+(h \d\d)?m\)$", description, re.M), event["UID"]


def test_calendar_description_has_location_facts() -> None:
    ics = feed(window_days=0).replace("\r\n ", "")

    assert re.search(
        r"X-WR-CALDESC:Daylight\\, night\\, twilight and the moon for Rome \(41\.9028\\, 12\.4964\)\\, "
        r"times in Europe/Rome\\, computed from NASA JPL's DE442 ephemeris\. "
        r"Daylight here ranges from 9h 0\dm \(Dec 2\d\) to 15h 1\dm \(Jun 2\d\) over the year\.",
        ics,
    )


def test_southern_hemisphere_season_names() -> None:
    # The March equinox falls on Mar 21 in Sydney's time zone
    ics = feed(lat=-33.8688, lon=151.2093, timezone="Australia/Sydney", today="2027-03-21", window_days=0)

    equinox = events_of_type(ics, "autumn-equinox")[0]
    assert equinox["SUMMARY"] == "🍂 Autumn equinox"
    assert equinox["DESCRIPTION"].startswith("The March equinox is at 07:24.")
    assert "Astronomical autumn begins." in equinox["DESCRIPTION"]


def test_season_uids_depend_on_location() -> None:
    def uid(lat: float, lon: float) -> str:
        return events_of_type(feed(lat=lat, lon=lon, today="2026-06-21", window_days=0), "summer-solstice")[0]["UID"]

    assert uid(41.9028, 12.4964) != uid(45.4642, 9.19)


def test_tropics_skip_solstice_claims_that_do_not_hold() -> None:
    quito = {"lat": -0.1807, "lon": -78.4678, "timezone": "America/Guayaquil", "window_days": 0}

    # Day length varies by seconds here, and the year's shortest day is not the solstice
    june = events_of_type(feed(**quito, today="2027-06-21"), "winter-solstice")[0]
    assert "shortest day" not in june["DESCRIPTION"]

    # Inside the tropics the noon sun is highest when it passes overhead, not at the solstice
    december = events_of_type(feed(**quito, today="2026-12-21"), "summer-solstice")[0]
    assert "In the tropics the sun is highest on two other days" in december["DESCRIPTION"]
    assert "at its highest of the year" not in december["DESCRIPTION"]


def test_mid_latitude_solstice_claims() -> None:
    solstice = text(events_of_type(feed(today="2026-12-21", window_days=0), "winter-solstice")[0])

    assert re.search(r"☀️ Sun\nNoon 1\d:\d\d, 25° high\nThe lowest noon sun of the year\n\n", solstice)
    assert solstice.endswith("🔆 Day length\nThe shortest day: 9h 08m\nLongest Jun 21: −6h 06m (−40%)")
    # Facts about other days go on those days; the one other date is the extreme it's compared with
    assert re.findall(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d+", solstice) == ["Jun 21"]


def test_sunrise_and_sunset_turning_points_get_their_own_days() -> None:
    # Bergamo: sunsets turn later on Dec 10, sunrises turn earlier on Jan 2
    ics = feed(
        lat=45.6894,
        lon=9.5694,
        today="2026-11-30",
        window_days=40,
        enabled={"civil": True, "nautical": False, "astro": False, "daylight": False},
    )

    sunset = events_of_type(ics, "sunset-earliest")[0]
    assert sunset["DTSTART"] == "20261210", "All day, on its own date"
    assert sunset["SUMMARY"] == "🌇 Sunsets start getting later"
    assert re.search(r"^Sunset at 16:3\d is the earliest it gets for months", sunset["DESCRIPTION"])
    assert "The days still get shorter for a while" in sunset["DESCRIPTION"]

    sunrise = events_of_type(ics, "sunrise-latest")[0]
    assert sunrise["DTSTART"] == "20270102"
    assert "The days are already getting longer" in sunrise["DESCRIPTION"]

    winter = events_of_type(ics, "meteorological-winter")[0]
    assert winter["DTSTART"] == "20261201"
    assert winter["SUMMARY"] == "🌡️ Meteorological winter begins"


def test_twelve_hours_of_daylight_near_the_equinoxes() -> None:
    ics = feed(
        today="2027-03-01",
        window_days=220,
        enabled={"civil": False, "nautical": False, "astro": False, "daylight": False},
    )

    spring = events_of_type(ics, "twelve-hours-rising")[0]
    autumn = events_of_type(ics, "twelve-hours-falling")[0]
    assert re.search(r"^202703(1\d)$", spring["DTSTART"]), "Before the Mar 20 equinox"
    assert re.search(r"^202709(2[4-9])$", autumn["DTSTART"]), "After the Sep 23 equinox"
    assert re.search(r"^Daylight is 1[12]h \d\dm today\\, the closest it gets to 12 hours", spring["DESCRIPTION"])
    assert r"before the spring equinox\, not on it" in spring["DESCRIPTION"]


def test_polar_transitions_get_their_own_days() -> None:
    ics = feed(lat=69.65, lon=18.96, timezone="Europe/Oslo", today="2026-11-25", window_days=60)

    begins = events_of_type(ics, "polar-night-begins")[0]
    ends = events_of_type(ics, "polar-night-ends")[0]
    assert begins["DTSTART"] == "20261128"
    # timeanddate.com: down all day on Jan 14, up 11:34-12:13 on Jan 15
    assert ends["DTSTART"] == "20270115", "The first day the sun rises: 11:35 on Jan 15, 2027"
    assert re.search(r"^The first sunrise after about 4\d days of polar night\.$", ends["DESCRIPTION"])


def test_midnight_sun_runs_to_the_last_date_without_a_sunset() -> None:
    """timeanddate.com: the sun stays up from Apr 19 to Aug 24, 2026; it first sets at 00:28 on Aug 25.

    That sunset belongs to the solar day of Aug 24, which runs to solar midnight, about 01:00.
    """
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-04-01", window_days=160)

    assert events_of_type(ics, "midnight-sun-begins")[0]["DTSTART"] == "20260419"
    ends = events_of_type(ics, "midnight-sun-ends")[0]
    assert ends["DTSTART"] == "20260825"
    assert ends["DESCRIPTION"] == "The first sunset after about 128 days of midnight sun."
    assert "Midnight sun from Apr 19 to Aug 24." in ics.replace("\r\n ", "")


def test_a_sunset_that_crosses_midnight_moves_the_short_way() -> None:
    """Longyearbyen's sunset moves from 23:44 on Apr 16, 2026 to 00:12 the next night: 28 minutes later."""
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-04-17", window_days=0)

    daylight = text(events_of_type(ics, "daylight")[0])
    assert "🔆 Daylight 02:07–00:12\n48m longer than yesterday (+3.8%)\n" in daylight
    # From ten minutes, to the minute
    assert "Sunrise 02:07, 20m earlier\n" in daylight
    assert "Sunset 00:12, 28m later\n" in daylight


def test_a_sun_that_only_skims_the_horizon_says_so() -> None:
    """Refraction keeps the sun in view with its centre a little below the horizon: no "-1° up"."""
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-04-19", window_days=0)
    assert re.search(
        r"☀️ Sun\n(.+\n)?Noon \d\d:\d\d, \d+° high\nLowest 00:56, skimming the horizon\n",
        text(events_of_type(ics, "daylight")[0]),
    )

    pole = feed(lat=90.0, lon=0.0, timezone="UTC", today="2026-03-19", window_days=0)
    assert "The sun circles the sky skimming the horizon all day" in text(events_of_type(pole, "daylight")[0])


def test_a_day_with_one_sunrise_or_sunset_keeps_it() -> None:
    """The sun rises at 01:39 on Apr 18, 2026 and stays up; on Aug 24 it sets at 00:29 the next morning."""
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-04-17", window_days=130)
    daylight = {e["DTSTART"]: e for e in events_of_type(ics, "daylight")}

    last_sunrise = daylight["20260417T233922Z"]
    assert last_sunrise["DTEND"] == "20260418T225649Z", "Up until solar midnight"
    # The share is the date's, as the 📊 block gives it: Apr 18 has 22h 21m of daylight, since the
    # event runs into Apr 19
    assert last_sunrise["SUMMARY"] == "🔆 23h 17m daylight (94%)"
    first_sunset = next(e for e in daylight.values() if e["DTEND"] == "20260824T222904Z")
    assert first_sunset["SUMMARY"] == "🔆 23h 29m daylight (100%)", "Up since solar midnight, all of Aug 24"
    assert [e["DTSTART"] for e in events_of_type(ics, "evening-civil-twilight") if e["DTSTART"].startswith("20260824")]


def test_the_last_fully_dark_night_is_kept() -> None:
    """On Mar 4, 2026 the sun rises through -18° just after midnight, and does not sink below it again."""
    ics = feed(lat=78.2232, lon=15.6267, timezone="Arctic/Longyearbyen", today="2026-03-03", window_days=2)

    nights = [text(n) for n in events_of_type(ics, "night")]
    assert "23:16–01:00 ✨ Dark sky" in nights[0], "The night of Mar 3 still has its dark sky"
    assert all("✨ Dark sky" not in night for night in nights[1:])
    assert events_of_type(ics, "white-nights-begins")[0]["DTSTART"] == "20260304"


def test_the_sun_rises_once_a_year_at_the_north_pole() -> None:
    """It rises at 12:21 UTC on Mar 18, 2026, after that day's solar noon (12:07): the day keeps it."""
    ics = feed(lat=90.0, lon=0.0, timezone="UTC", today="2026-03-17", window_days=3)

    assert events_of_type(ics, "polar-night-ends")[0]["DTSTART"] == "20260318"
    assert events_of_type(ics, "midnight-sun-begins")[0]["DTSTART"] == "20260319"
    assert any(e["DTSTART"] == "20260318T122104Z" for e in events_of_type(ics, "daylight"))


@pytest.mark.parametrize(("lat", "zone"), [(90.0, "UTC"), (-90.0, "Antarctica/McMurdo")])
def test_no_event_at_a_pole_ends_before_it_starts(lat: float, zone: str) -> None:
    """The year's one sunrise or sunset can fall after solar noon there; twilight keeps to its side of noon."""
    ics = feed(lat=lat, lon=0.0, timezone=zone, today="2026-01-01", window_days=365)

    timed = [e for e in events(ics) if e["DTSTART"].endswith("Z")]
    assert timed
    assert all(e["DTSTART"] < e["DTEND"] for e in timed)


def test_no_meteorological_seasons_in_the_tropics() -> None:
    ics = feed(lat=-0.1807, lon=-78.4678, timezone="America/Guayaquil", today="2026-11-30", window_days=3)

    assert [e for e in events(ics) if e["UID"].startswith("meteorological-")] == []


def test_twilight_events_open_at_their_schedule() -> None:
    dawn = text(
        events_of_type(
            feed(window_days=0, enabled={"civil": True, "nautical": False, "astro": False, "daylight": True}),
            "morning-civil-twilight",
        )[0]
    )

    assert dawn.startswith("🕒 This morning\n")
    assert dawn.find("🕒 This morning") < dawn.find("ℹ️ About")
    # With every twilight an event, the schedule still lists them all in order, its own entry marked
    nautical = text(events_of_type(feed(window_days=0), "morning-nautical-twilight")[0])
    assert re.match(
        r"🕒 This morning\n\d\d:\d\d–\d\d:\d\d 🌌 Astronomical\n\u00a0\u00a0Full dark gives way to a faint glow\n"
        r"👉 \d\d:\d\d–\d\d:\d\d ⚓ Nautical\n\u00a0\u00a0Horizon appears as stars fade\n"
        r"\u00a0\u00a0Light grows in the \w+ \(\d+°\)\n\d\d:\d\d–\d\d:\d\d 🌅 Civil\n"
        r"\u00a0\u00a0No lamps needed from first light\n\d\d:\d\d ☀️ Sunrise\n\nℹ️ About\n",
        nautical,
    )


@pytest.mark.parametrize(
    "enabled",
    [
        ALL_TYPES,
        {"civil": True, "nautical": False, "astro": False, "daylight": False},
        {"civil": False, "nautical": True, "astro": True, "daylight": True},
        {"civil": True, "nautical": False, "astro": False, "daylight": False, "photo": True},
    ],
)
def test_every_twilight_and_photo_event_points_at_itself_in_its_schedule(enabled: dict[str, bool]) -> None:
    ics = feed(today="2026-11-15", window_days=1, enabled=enabled)
    twilights = [e for e in events(ics) if "-twilight-" in e["UID"] or "-hour-" in e["UID"]]
    assert twilights
    for event in twilights:
        description = text(event)
        assert description.startswith("🕒 "), event["UID"]
        assert description.count("👉 ") == 1, event["UID"]


def test_night_gives_the_moonless_window() -> None:
    def night(today: str) -> str:
        return events_of_type(feed(today=today, window_days=0), "night")[0]["DESCRIPTION"]

    # The moon sets at 21:44:50 (USNO rounds it to 21:45) and the dark sky ends at astronomical dawn:
    # the moonless line names the moonset, which gets no line of its own
    assert re.search(r"lit\\nMoonless from set 21:44 to 05:2\d\\n", night("2026-11-15"))
    assert "Moonset 21:44" not in night("2026-11-15")
    # A moonrise in the dark sky ends the moonless part
    assert re.search(r"Moonless from 18:\d\d to rise \d\d:\d\d\\n", night("2026-11-29"))
    # The Dec 24 full moon at 02:28 falls in the night of Dec 23: a line of its own, after the phase
    assert re.search(r"Moon\\n\w+ \w+\\, \d+% lit\\nFull Moon at 02:28\\n", night("2026-12-23"))
    assert "Next:" not in night("2026-11-15")
    assert r"Moonless sky: none\, moon up" in night("2026-11-24")
    assert "Moonless sky: all the dark hours" in night("2026-11-10")
    assert "While up" not in night("2026-11-10"), "No brightness note when the moon never rises"


def test_moon_emoji_is_mirrored_south_of_the_equator() -> None:
    # Waxing crescent on Nov 15, 2026: lit on the right from Rome, on the left from Sydney
    def night(**place: float | str) -> dict[str, str]:
        return events_of_type(feed(**place, today="2026-11-15", window_days=0), "night")[0]

    rome = night()
    sydney = night(lat=-33.8688, lon=151.2093, timezone="Australia/Sydney")
    assert rome["SUMMARY"].startswith("🌒 ") and " night (" in rome["SUMMARY"]
    assert sydney["SUMMARY"].startswith("🌘 ") and " night (" in sydney["SUMMARY"]
    assert r"🌘 Moon\nWaxing Crescent" in sydney["DESCRIPTION"]


def test_blue_and_golden_hour_appear_only_on_daylight() -> None:
    ics = feed(today="2026-11-15", window_days=0)

    for kind in ["morning-civil-twilight", "evening-civil-twilight"]:
        twilight = events_of_type(ics, kind)[0]
        assert "golden hour" not in twilight["DESCRIPTION"].lower(), kind
        assert "blue hour" not in twilight["DESCRIPTION"].lower(), kind

    # A schedule under its own header: morning, then evening, each in time order
    daylight = text(events_of_type(ics, "daylight")[0])
    assert re.search(
        r"📷 Blue and golden hour\n\d\d:\d\d–(\d\d:\d\d) Blue hour\n\1–\d\d:\d\d Golden hour\n"
        r"\d\d:\d\d–(\d\d:\d\d) Golden hour\n\2–\d\d:\d\d Blue hour\n",
        daylight,
    )
    assert "photographers' rules of thumb" in daylight


def test_blue_and_golden_hour_are_schedule_notes_without_a_daylight_event() -> None:
    civil_only = {"civil": True, "nautical": False, "astro": False, "daylight": False}
    ics = feed(today="2026-11-15", window_days=0, enabled=civil_only)
    dawn = text(events_of_type(ics, "morning-civil-twilight")[0])
    dusk = text(events_of_type(ics, "evening-civil-twilight")[0])

    # Morning blue hour under civil twilight, which holds it; golden hour under the sunrise it spans;
    # then the sun and the daylight, and About says what they are
    assert re.search(
        r"👉 \S+ 🌅 Civil\n(?:\u00a0\u00a0[^📷\n]+\n)+\u00a0\u00a0📷 Blue hour \d\d:\d\d–(\d\d:\d\d)\n"
        r"\d\d:\d\d ☀️ Sunrise\n\u00a0\u00a0📷 Golden hour \1–\d\d:\d\d\n\n"
        r"☀️ Sun\nSunrise \d\d:\d\d, .+\nNoon .+\n\n📊 24 hours, midnight to midnight\n(?:.+\n)+\n🔆 Daylight .+\n",
        dawn,
    )
    assert dawn.count("📷") == 2, "Only the morning's"
    assert "photographers' rules of thumb" in dawn.split("ℹ️ About")[1]

    # Evening golden hour under the sunset, blue hour under civil twilight; the sun follows
    assert re.search(
        r"^🕒 This evening\n(\d\d:\d\d) ☀️ Sunset\n\u00a0\u00a0📷 Golden hour \d\d:\d\d–(\d\d:\d\d)\n"
        r"👉 \1–\d\d:\d\d 🌇 Civil\n(?:\u00a0\u00a0[^📷\n]+\n)+\u00a0\u00a0📷 Blue hour \2–\d\d:\d\d\n"
        r"\d\d:\d\d–\d\d:\d\d ⚓ Nautical\n",
        dusk,
    )
    assert re.search(
        r"\n\n☀️ Sun\nSunset \d\d:\d\d, .+\n\n📊 24 hours, midnight to midnight\n(?:.+\n)+\n🌙 Night .+\n", dusk
    )

    # Without civil twilight as an event, the notes go under the listed civil twilight and the sun, the
    # morning's on dawn and the evening's on dusk; the nautical twilights say how sunrise and sunset moved
    nautical = {"civil": False, "nautical": True, "astro": False, "daylight": False}
    nautical_ics = feed(today="2026-11-15", window_days=0, enabled=nautical)
    nautical_dawn = text(events_of_type(nautical_ics, "morning-nautical-twilight")[0])
    nautical_dusk = text(events_of_type(nautical_ics, "evening-nautical-twilight")[0])
    assert re.search(
        r"\n\S+ 🌅 Civil\n\u00a0\u00a0No lamps needed from first light\n\u00a0\u00a0📷 Blue hour \S+\n"
        r"\S+ ☀️ Sunrise\n\u00a0\u00a0📷 Golden hour \S+\n\n",
        nautical_dawn,
    )
    assert re.search(
        r"\S+ ☀️ Sunset\n\u00a0\u00a0📷 Golden hour \S+\n\S+ 🌇 Civil\n\u00a0\u00a0No lamps needed until last light\n"
        r"\u00a0\u00a0📷 Blue hour \S+\n👉 ",
        nautical_dusk,
    )
    assert "☀️ Sun\nSunrise " in nautical_dawn
    assert "☀️ Sun\nSunset " in nautical_dusk

    # Only the twilights nearest sunrise and sunset carry them, and never as entries of their own
    twilights = {"civil": True, "nautical": True, "astro": True, "daylight": False}
    every = feed(today="2026-11-15", window_days=0, enabled=twilights)
    for kind in ["nautical", "astronomical"]:
        for half in ["morning", "evening"]:
            assert "📷" not in text(events_of_type(every, f"{half}-{kind}-twilight")[0]), (half, kind)
    for ics_ in (ics, nautical_ics, every):
        assert not re.search(r"^\S+ 📷", "\n".join(text(e) for e in events(ics_)), re.M)


def test_schedules_are_in_time_order_without_nested_sections() -> None:
    ics = feed(window_days=0, enabled={"civil": True, "nautical": False, "astro": False, "daylight": False})
    for kind in ["morning-civil-twilight", "evening-civil-twilight"]:
        description = text(events_of_type(ics, kind)[0])
        starts = re.findall(r"^(\d\d:\d\d)–\d\d:\d\d ", description, re.M)
        assert sorted(starts) == starts, f"{kind}: schedule in time order"
        # Each section starts after a blank line: a heading never follows a schedule line directly
        assert not re.search(r"^\d\d:\d\d–.+\n(☀️|🌙|🌒|🕒) ", description, re.M), f"{kind}: no nested sections"


def test_daylight_and_night_blocks_appear_once_on_the_nearest_twilight() -> None:
    ics = feed(window_days=0, enabled={"civil": True, "nautical": True, "astro": True, "daylight": False})

    def count(kind: str, needle: str) -> int:
        """Lines of the event's description that start with the needle."""
        return sum(1 for line in text(events_of_type(ics, kind)[0]).split("\n") if line.startswith(needle))

    # Daylight on the last twilight before sunrise, Night on the first one after sunset, where it starts;
    # the dark sky on the last evening twilight, which it follows
    assert count("morning-civil-twilight", "🔆 Daylight") == 1
    assert count("morning-nautical-twilight", "🔆 Daylight") == 0
    assert count("morning-astronomical-twilight", "🔆 Daylight") == 0
    assert count("evening-civil-twilight", "🌙 Night") == 1
    assert count("evening-nautical-twilight", "🌙 Night") == 0
    assert count("evening-astronomical-twilight", "🌙 Night") == 0
    assert "✨ Dark sky" in text(events_of_type(ics, "evening-astronomical-twilight")[0])
    assert "✨ Dark sky" not in text(events_of_type(ics, "evening-civil-twilight")[0])
    # Sunrise on the twilight nearest it, sunset on the one nearest it (by its time: the sequence line
    # starts with "Sunset" too)
    assert count("morning-civil-twilight", "Sunrise 0") == 1
    assert count("evening-civil-twilight", "Sunset 1") == 1
    for kind in ["morning-nautical-twilight", "evening-nautical-twilight", "evening-astronomical-twilight"]:
        assert count(kind, "☀️ Sun") == 0, kind


def test_deep_polar_night_lasts_around_the_clock() -> None:
    # At 88°S the noon sun stays below the horizon all through May, so each night runs from solar noon
    # to solar noon, which falls at 23:56 local time. From May 21 (UTC) the noon sun is also more than
    # 18° below: the dark sky lasts around the clock too.
    ics = feed(lat=-88.0, lon=0.0, timezone="Antarctica/McMurdo", today="2027-05-19", window_days=4)
    nights = events_of_type(ics, "night")

    assert len(nights) == 5
    for i in range(1, len(nights)):
        assert nights[i - 1]["DTEND"] == nights[i]["DTSTART"], "Nights join up without gaps"
    assert all(" 24h 00m night (100%)" in n["SUMMARY"] for n in nights)
    assert r"🌙 Night\nPolar night: the sun stays below the horizon all day" in nights[3]["DESCRIPTION"]
    assert "this year's nights" not in nights[3]["DESCRIPTION"]
    # The sun climbs past 18° below for 38 minutes, 23:33 to 00:11, then stays under it
    assert "01:41–23:33 ✨ Dark sky" in text(nights[1])
    assert "from 00:11 ✨ Dark sky" in text(nights[2])
    assert "All night ✨ Dark sky" in text(nights[3])


def test_night_length_sits_between_the_years_shortest_and_longest() -> None:
    solstice = text(events_of_type(feed(today="2026-12-21", window_days=0), "night")[0])
    november = text(events_of_type(feed(today="2026-11-15", window_days=0), "night")[0])

    assert re.search(r"^The longest night of the year\nShortest Jun 2\d: \+\d+h \d\dm \(\+\d+%\)$", solstice, re.M)
    assert re.search(
        r"^Shortest Jun 2\d: \+.+\nLongest Dec 2\d: −\d+m \(−\d\.\d%\)\nLonger than \d+ of 365 nights \(\d+%\)$",
        november,
        re.M,
    )


def test_year_extremes_fall_on_the_solstices() -> None:
    # Rome, New York, Tokyo and Sydney, plus a leap year: shortest and longest day at the solstices
    places = [
        (41.9028, 12.4964, "Europe/Rome", 2026),
        (40.7128, -74.006, "America/New_York", 2026),
        (35.6762, 139.6503, "Asia/Tokyo", 2026),
        (-33.8688, 151.2093, "Australia/Sydney", 2026),
        (41.9028, 12.4964, "Europe/Rome", 2028),
    ]
    for lat, lon, zone, y in places:
        with clock.use_zone(zone):
            offset = clock.LocalDate.parse(f"{y}-01-15", clock.zone(zone)).set_time(12, 0).offset() / 3600
            year = year_summary(Place(lat, lon), y, offset)
            short = clock.format_local_time(year["daylight_min"][1], "{month_short} {day}")
            long = clock.format_local_time(year["daylight_max"][1], "{month_short} {day}")
        winter, summer = (r"^Dec 2[0-2]$", r"^Jun 2[0-2]$") if lat > 0 else (r"^Jun 2[0-2]$", r"^Dec 2[0-2]$")
        assert re.search(winter, short), f"{zone} {y} shortest day"
        assert re.search(summer, long), f"{zone} {y} longest day"


def test_the_zone_is_restored() -> None:
    feed(window_days=0)

    assert clock.current_zone() == "UTC"


MOON_ONLY = {"civil": False, "nautical": False, "astro": False, "daylight": False, "moon": True}


def test_moon_events_are_the_principal_phases() -> None:
    ics = feed(enabled=MOON_ONLY, today="2026-12-01", window_days=30)
    phases = [(e["DTSTART"], e["SUMMARY"]) for e in events(ics) if "moon" in e["UID"] or "quarter" in e["UID"]]
    assert phases == [
        ("20261201", "🌗 Last Quarter"),
        ("20261209", "🌑 New Moon"),
        ("20261217", "🌓 First Quarter"),
        ("20261224", "🌕 Full Moon"),
        ("20261230", "🌗 Last Quarter"),
    ]
    full = text(events_of_type(ics, "full-moon")[0])
    assert full.startswith("Full Moon at 02:28, 100% lit\nMoonset ")
    assert "Supermoon, 356,700 km away\nIt looks 8% larger than an average full moon." in full
    # No moon events without moon=1
    assert not events_of_type(feed(today="2026-12-01", window_days=30), "full-moon")


def test_a_months_second_full_moon_is_a_blue_moon() -> None:
    ics = feed(enabled=MOON_ONLY, today="2026-05-01", window_days=31)
    first, second = (text(e) for e in events_of_type(ics, "full-moon"))
    assert "blue moon" not in first
    assert "A blue moon: the month's second full moon." in second


def test_lunar_eclipses_only_where_the_moon_is_up() -> None:
    # 2026-03-03, greatest at 11:33 UTC: night in Los Angeles, midday in Rome
    def eclipses(**place: Any) -> list[str]:
        ics = feed(enabled=MOON_ONLY, today="2026-03-03", window_days=0, **place)
        return [e["SUMMARY"] for e in events_of_type(ics, "total-lunar-eclipse")]

    assert eclipses(lat=34.0522, lon=-118.2437, timezone="America/Los_Angeles") == ["🔴 Total lunar eclipse"]
    assert eclipses() == []


CIVIL_PHOTO = {"civil": True, "nautical": False, "astro": False, "daylight": False, "photo": True}


def test_golden_and_blue_hours_are_events_and_leave_the_schedules() -> None:
    plain = feed(enabled=CIVIL_PHOTO | {"photo": False}, today="2026-11-30", window_days=0)
    photo = feed(enabled=CIVIL_PHOTO, today="2026-11-30", window_days=0)
    assert "📷 Golden hour" in text(events_of_type(plain, "evening-civil-twilight")[0])
    assert "📷" not in text(events_of_type(photo, "evening-civil-twilight")[0])
    hours = [e["SUMMARY"] for e in events(photo) if "-hour-" in e["UID"]]
    assert hours == [
        "🔵 Morning blue hour",
        "🟠 Morning golden hour",
        "🟠 Evening golden hour",
        "🔵 Evening blue hour",
    ]
    # Laid out like a twilight: the evening's light and the sunset, its own entry marked with where the
    # light comes from; the moon; the sun's path opening About
    golden = text(events_of_type(photo, "evening-golden-hour")[0])
    assert re.match(
        r"🕒 This evening\n👉 \d\d:\d\d–(\d\d:\d\d) 🟠 Golden hour\n\u00a0\u00a0Warm, low light, long shadows\n"
        r"\u00a0\u00a0Light lingers in the WSW \(241°\)\n16:40 ☀️ Sunset\n\1–\d\d:\d\d 🔵 Blue hour\n"
        r"\u00a0\u00a0Deep, even blue sky\n\n🌖 Moon\nBelow the horizon\n\n"
        r"ℹ️ About\nThe sun sinks from 6° above the horizon to 4° below\. ",
        golden,
    )
    blue = text(events_of_type(photo, "morning-blue-hour")[0])
    assert re.match(r"🕒 This morning\n👉 \S+ 🔵 Blue hour\n.+\n.+\n\S+ 🟠 Golden hour\n.+\n\S+ ☀️ Sunrise\n\n", blue)


def test_a_midday_golden_hour_joins_both_halves_of_the_day() -> None:
    """Tromsø in late November: the sun never climbs past 6°, so one golden hour spans the sunrise and the sunset."""
    tromso = {"lat": 69.65, "lon": 18.96, "timezone": "Europe/Oslo", "window_days": 0, "today": "2026-11-27"}
    ics = feed(enabled=CIVIL_PHOTO, **tromso)
    golden = text(events_of_type(ics, "golden-hour")[0])
    assert re.match(
        r"🕒 Today\n\S+ 🔵 Blue hour\n.+\n👉 \S+ 🟠 Golden hour\n\u00a0\u00a0Warm, low light, long shadows\n"
        r"\S+ ☀️ Sunrise\n\S+ ☀️ Sunset\n\S+ 🔵 Blue hour\n.+\n\n\S+ Moon\n",
        golden,
    )
    assert "ℹ️ About\nThe sun stays under 6° above the horizon all day. " in golden
    # The morning's schedule runs on through it to the sunrise, the evening's from it
    assert re.search(
        r"👉 \S+ 🔵 Blue hour\n.+\n.+\n\S+ 🟠 Golden hour\n.+\n\S+ ☀️ Sunrise\n",
        text(events_of_type(ics, "morning-blue-hour")[0]),
    )
    assert re.match(
        r"🕒 This evening\n\S+ 🟠 Golden hour\n.+\n\S+ ☀️ Sunset\n👉 ", text(events_of_type(ics, "evening-blue-hour")[0])
    )


def test_the_daylight_event_leaves_out_the_hours_with_photo_events() -> None:
    enabled = {**ALL_TYPES, "photo": True}
    daylight = text(events_of_type(feed(enabled=enabled, today="2026-11-30", window_days=0), "daylight")[0])
    assert "📷" not in daylight and "golden hour" not in daylight


def test_compass_points() -> None:
    from sunrise_sunset_calendar.describe import compass_point

    # Each point covers 22.5°: N from 348.75° to 11.25°
    azimuths = (0, 11.2, 11.3, 121, 239, 348.7, 348.8, 359.9)
    assert [compass_point(a) for a in azimuths] == ["N", "N", "NNE", "ESE", "WSW", "NNW", "N", "N"]


def alarms(ics: str) -> list[tuple[str, int]]:
    """Each alarm as its event's UID and the moment it goes off; an all-day event starts at midnight UTC."""
    units = {"H": 3600, "M": 60, "S": 1}
    found = []
    for block in re.findall(r"BEGIN:VEVENT\r\n(.*?)END:VEVENT", ics.replace("\r\n ", ""), re.S):
        uid = re.search(r"^UID:(.*)\r$", block, re.M)
        start = re.search(r"^DTSTART[^:]*:(.*)\r$", block, re.M)
        assert uid is not None and start is not None
        for sign, number, unit in re.findall(r"^TRIGGER:(-?)PT(\d+)([HMS])\r$", block, re.M):
            offset = int(number) * units[unit]
            found.append((uid[1], ical_timestamp(start[1]) + (-offset if sign else offset)))
    assert len(found) == ics.count("BEGIN:VALARM"), "Every alarm has a trigger relative to the start"
    return found


@pytest.mark.parametrize(
    "enabled",
    [
        pytest.param({"civil": True}, id="civil"),
        pytest.param({"daylight": True}, id="daylight"),
        pytest.param({"nautical": True, "daylight": True}, id="nautical-daylight"),
        pytest.param(ALL_TYPES | {"moon": True, "photo": True}, id="all"),
    ],
)
def test_sun_alarms_go_off_once_before_each_sunrise_and_sunset(enabled: dict[str, bool]) -> None:
    window = {"today": "2026-10-15", "window_days": 30}
    # Daylight runs from sunrise to sunset
    daylight = events_of_type(feed(**window), "daylight")
    expected = sorted(ical_timestamp(e[edge]) - 1800 for e in daylight for edge in ("DTSTART", "DTEND"))
    flags = {"civil": False, "nautical": False, "astro": False, "daylight": False} | enabled
    ics = feed(**window, enabled=flags, sun_alert=1800)
    assert sorted(at for _, at in alarms(ics)) == expected


def test_no_sun_alarms_without_a_twilight_or_daylight() -> None:
    photo = {"civil": False, "nautical": False, "astro": False, "daylight": False, "photo": True}
    assert "BEGIN:VALARM" not in feed(enabled=photo, today="2026-10-15", window_days=30, sun_alert=1800)


def test_no_sun_alarms_without_a_sunrise() -> None:
    """Tromsø in June: the midnight sun has no sunrise or sunset to warn of."""
    ics = feed(lat=69.65, lon=18.96, timezone="Europe/Oslo", today="2026-06-15", window_days=10, sun_alert=1800)
    assert "BEGIN:VALARM" not in ics


def test_all_day_events_alarm_at_the_set_time() -> None:
    ics = feed(today="2026-12-01", window_days=30, day_alert=9 * 3600)
    all_day = [e["UID"] for e in events(ics) if len(e["DTSTART"]) == 8]
    assert "winter-solstice-20261221-41.9028-12.4964@sun-calendar" in all_day
    assert [uid for uid, _ in alarms(ics)] == all_day
    assert ics.count("TRIGGER:PT9H\r\n") == len(all_day)
    # The day before at 18:00
    assert feed(today="2026-12-01", window_days=30, day_alert=-6 * 3600).count("TRIGGER:-PT6H\r\n") == len(all_day)


def test_no_alarms_unless_asked_for() -> None:
    assert "VALARM" not in feed(enabled=ALL_TYPES | {"moon": True, "photo": True}, window_days=60)
