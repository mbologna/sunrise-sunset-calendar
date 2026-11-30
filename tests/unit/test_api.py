"""The JSON endpoint's content: positions, the day's events and what comes next."""

from __future__ import annotations

from itertools import pairwise

from sunrise_sunset_calendar import api, clock
from sunrise_sunset_calendar.astronomy import moon_phase, sun_events
from sunrise_sunset_calendar.feed import Options, generate_calendar
from sunrise_sunset_calendar.formatting import format_duration
from sunrise_sunset_calendar.place import Place

ROME = (41.9028, 12.4964, "Europe/Rome")


def rome_at(text: str) -> dict:
    with clock.use_zone("Europe/Rome"):
        ts = clock.LocalDate.parse(text[:10], clock.zone("Europe/Rome")).set_time(int(text[11:13]), int(text[14:16])).ts
    return api.now_json(Place(*ROME[:2]), ROME[2], ts)


def test_noon_in_rome() -> None:
    data = rome_at("2026-11-20 11:56")
    sun = data["sun"]
    assert sun["period"] == "daylight" and sun["up"] is True
    assert 170 < sun["azimuth"] < 190, "Due south near solar noon"
    assert 27 < sun["altitude"] < 29
    assert sun["next"]["event"] == "sunset"

    with clock.use_zone("Europe/Rome"):
        events = sun_events(clock.LocalDate.parse("2026-11-20", clock.zone("Europe/Rome")), Place(41.9028, 12.4964))
    sunrise = clock.LocalDate.from_timestamp(events["sunrise"], clock.zone("Europe/Rome")).wall.isoformat()
    day = data["day"]
    assert day["date"] == "2026-11-20"
    assert day["events"]["sunrise"].startswith(sunrise)
    assert day["events"]["nautical_dawn"] < day["events"]["civil_dawn"] < day["events"]["sunrise"]
    # Weather apps' first light is civil dawn, already there: no separate key
    assert "first_light" not in day["events"]


def test_night_in_rome() -> None:
    data = rome_at("2026-11-20 03:00")
    assert data["sun"]["period"] == "dark" and data["sun"]["up"] is False
    assert data["sun"]["next"]["event"] == "astronomical_dawn"


def test_polar_night_in_tromso() -> None:
    with clock.use_zone("Europe/Oslo"):
        ts = clock.LocalDate.parse("2026-12-21", clock.zone("Europe/Oslo")).set_time(12, 0).ts
    data = api.now_json(Place(69.6492, 18.9553), "Europe/Oslo", ts)
    assert data["day"]["events"]["sunrise"] is None and data["day"]["events"]["sunset"] is None
    assert data["day"]["polar"] == "night"
    assert data["day"]["hours"]["daylight"] == {"seconds": 0, "percent": 0.0}
    assert data["sun"]["period"] == "civil_twilight", "The sun climbs to about 3° below the horizon at noon"


def test_moon_agrees_with_the_phase_calculation() -> None:
    data = rome_at("2026-11-20 12:42")
    with clock.use_zone("Europe/Rome"):
        phase = moon_phase(clock.local_timestamp(2026, 11, 20, 12, 42))
    assert data["moon"]["phase"] == phase["phase_name"]
    assert data["moon"]["illumination"] == phase["illumination"]
    assert data["moon"]["next_phase"]["name"] == phase["next_phase"]["name"]
    assert data["moon"]["next_rise"].startswith("2026-11-20T14:0"), "USNO: 14:06"


def test_day_length_against_yesterday_and_the_year() -> None:
    today = rome_at("2026-11-22 12:00")["day"]["daylight"]
    assert today["vs_yesterday"] == {"seconds": -110, "percent": -0.32}
    assert today["year"] == {
        "shortest": {"date": "2026-12-21", "day_length": 32854},
        "longest": {"date": "2026-06-21", "day_length": 54834},
        "shorter_days": 58,
        "days": 365,
    }


def test_day_length_comparisons_match_the_feed() -> None:
    """The API's numbers are the ones the feed's Daylight event shows, unrounded."""
    today = rome_at("2026-11-22 12:00")["day"]["daylight"]
    enabled = {"civil": False, "nautical": False, "astro": False, "daylight": True}
    ics = generate_calendar(Options(*ROME, enabled=enabled, past_days=0, window_days=0, today="2026-11-22")).replace(
        "\r\n ", ""
    )
    assert "1m 50s shorter than yesterday (−0.3%)" in ics
    assert f"Longer than {today['year']['shorter_days']} of {today['year']['days']} days" in ics


def test_day_length_in_a_polar_year() -> None:
    """Days tie at 0 and 24 hours: the extremes are the first such days, and nothing compares with 0."""
    with clock.use_zone("Europe/Oslo"):
        ts = clock.LocalDate.parse("2026-12-21", clock.zone("Europe/Oslo")).set_time(12, 0).ts
    today = api.now_json(Place(69.6492, 18.9553), "Europe/Oslo", ts)["day"]["daylight"]
    assert today["vs_yesterday"] == {"seconds": 0, "percent": None}
    assert today["year"]["shortest"]["day_length"] == 0
    assert today["year"]["longest"]["day_length"] == 86400
    assert today["year"]["shorter_days"] == 0


def test_the_dates_hours_tile_it_and_match_the_feed() -> None:
    """The timeline runs midnight to midnight without gaps, and its hours are the feed's 📊 block, unrounded."""
    day = rome_at("2026-11-22 12:00")["day"]
    timeline = day["timeline"]
    assert timeline[0]["start"] == "2026-11-22T00:00:00+01:00" and timeline[-1]["end"] == "2026-11-23T00:00:00+01:00"
    assert all(a["end"] == b["start"] for a, b in pairwise(timeline))
    assert [s["period"] for s in timeline][:5] == [
        "dark",
        "astronomical_twilight",
        "nautical_twilight",
        "civil_twilight",
        "daylight",
    ]
    hours = day["hours"]
    assert list(hours) == ["daylight", "night"]
    assert sum(h["seconds"] for h in hours.values()) == 86400
    assert abs(sum(h["percent"] for h in hours.values()) - 100) < 0.02
    enabled = {"civil": False, "nautical": False, "astro": False, "daylight": True}
    ics = generate_calendar(Options(*ROME, enabled=enabled, past_days=0, window_days=0, today="2026-11-22"))
    assert (
        f"🟨 Daylight · {format_duration(hours['daylight']['seconds'])} · {round(hours['daylight']['percent'])}%" in ics
    )


def test_tonight_against_last_night() -> None:
    """Tonight runs from sunset to the next sunrise; the dark sky, astronomical night, sits inside it."""
    day = rome_at("2026-11-22 12:00")["day"]
    night = day["night"]
    assert night["start"] == day["events"]["sunset"]
    assert night["start"].startswith("2026-11-22T16:") and night["end"].startswith("2026-11-23T07:")
    assert night["vs_last_night"]["seconds"] > 0, "Nights still lengthen in November"
    dark = night["dark"]
    assert dark["start"] == day["events"]["astronomical_dusk"] and dark["end"].startswith("2026-11-23T05:")
    assert night["start"] < dark["start"] and dark["end"] < night["end"]


def test_a_white_night_has_no_dark_sky() -> None:
    with clock.use_zone("Europe/Helsinki"):
        ts = clock.LocalDate.parse("2026-06-21", clock.zone("Europe/Helsinki")).set_time(12, 0).ts
    night = api.now_json(Place(60.1699, 24.9384), "Europe/Helsinki", ts)["day"]["night"]
    assert night["start"].startswith("2026-06-21T22:") and night["dark"] is None


def test_no_night_under_the_midnight_sun() -> None:
    with clock.use_zone("Arctic/Longyearbyen"):
        ts = clock.LocalDate.parse("2026-06-21", clock.zone("Arctic/Longyearbyen")).set_time(12, 0).ts
    day = api.now_json(Place(78.2232, 15.6267), "Arctic/Longyearbyen", ts)["day"]
    assert day["night"] is None
    assert day["timeline"] == [
        {"period": "daylight", "start": "2026-06-21T00:00:00+02:00", "end": "2026-06-22T00:00:00+02:00"}
    ]
    assert day["hours"]["daylight"] == {"seconds": 86400, "percent": 100.0}
