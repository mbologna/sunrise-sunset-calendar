"""A date's 24 hours: the periods that tile it, their shares, and the 📊 block that draws them."""

from __future__ import annotations

from itertools import pairwise

import pytest

from sunrise_sunset_calendar import clock
from sunrise_sunset_calendar.formatting import format_hours_block
from sunrise_sunset_calendar.periods import day_timeline, span_length, whole_percentages
from sunrise_sunset_calendar.place import Place
from sunrise_sunset_calendar.year import year_summary

MAPELLO = (45.7, 9.55, "Europe/Rome")
LONGYEARBYEN = (78.2232, 15.6267, "Arctic/Longyearbyen")
HELSINKI = (60.1699, 24.9384, "Europe/Helsinki")
# Solar noon near 13:45 on the clock in summer: a clock day reaches far into the next solar day
VIGO = (42.2406, -8.7207, "Europe/Madrid")


def timeline(place: tuple[float, float, str], date: str) -> tuple[dict, clock.LocalDate]:
    lat, lon, name = place
    with clock.use_zone(name):
        day = clock.LocalDate.parse(date, clock.zone(name))
        return day_timeline(day, Place(lat, lon)), day


def block(place: tuple[float, float, str], date: str) -> str:
    t, day = timeline(place, date)
    with clock.use_zone(place[2]):
        return format_hours_block(t, day)


@pytest.mark.parametrize(
    ("place", "date"),
    [
        (MAPELLO, "2026-11-30"),
        (MAPELLO, "2026-03-29"),  # 23 hours
        (MAPELLO, "2026-10-25"),  # 25 hours
        (LONGYEARBYEN, "2026-06-10"),  # midnight sun
        (LONGYEARBYEN, "2026-08-25"),  # the first sunset after it
        (LONGYEARBYEN, "2026-12-10"),  # polar night
        (HELSINKI, "2026-06-21"),  # white night
        (VIGO, "2026-07-01"),
    ],
)
def test_segments_tile_the_date(place: tuple[float, float, str], date: str) -> None:
    t, day = timeline(place, date)
    segments = t["segments"]
    start, end = day.ts, day.add_days(1).ts
    assert segments[0][0] == start and segments[-1][1] == end
    assert all(a[1] == b[0] and a[2] != b[2] for a, b in pairwise(segments))
    assert sum(t["seconds"].values()) == t["length"] == end - start
    assert sum(t["percent"].values()) == 100


def test_an_ordinary_day_runs_through_every_period_in_order() -> None:
    t, _ = timeline(MAPELLO, "2026-11-30")
    assert [kind for _, _, kind in t["segments"]] == [
        "dark",
        "astronomical_twilight",
        "nautical_twilight",
        "civil_twilight",
        "daylight",
        "civil_twilight",
        "nautical_twilight",
        "astronomical_twilight",
        "dark",
    ]
    # The night, the sun down, holds the twilights and the dark sky
    assert t["percent"] == {"daylight": 37, "night": 63}


def test_dst_days_have_23_and_25_hours() -> None:
    assert sum(timeline(MAPELLO, "2026-03-29")[0]["seconds"].values()) == 23 * 3600
    assert sum(timeline(MAPELLO, "2026-10-25")[0]["seconds"].values()) == 25 * 3600
    assert block(MAPELLO, "2026-03-29").startswith("📊 23 hours, midnight to midnight\n")


def test_polar_extremes() -> None:
    assert timeline(LONGYEARBYEN, "2026-06-10")[0]["percent"] == {"daylight": 100, "night": 0}
    assert timeline(LONGYEARBYEN, "2026-12-10")[0]["percent"] == {"daylight": 0, "night": 100}
    # A white night is never fully dark, but the sun sets: it is a night all the same
    white = timeline(HELSINKI, "2026-06-21")[0]
    assert white["percent"] == {"daylight": 79, "night": 21}
    assert "dark" not in [kind for _, _, kind in white["segments"]]


def test_shares_add_up_to_100_within_a_point_of_exact() -> None:
    """Shares add up to 100, each within a point of its exact value: the largest remainders round up."""
    assert whole_percentages({"daylight": 32460, "night": 53940}) == {"daylight": 38, "night": 62}
    assert whole_percentages({"daylight": 1, "twilight": 1, "night": 1}) == {
        "daylight": 34,
        "twilight": 33,
        "night": 33,
    }
    assert whole_percentages({"daylight": 86400, "twilight": 0, "night": 0}) == {
        "daylight": 100,
        "twilight": 0,
        "night": 0,
    }


def test_block_draws_two_hour_cells_and_lists_the_lights() -> None:
    assert block(MAPELLO, "2026-11-30") == (
        "📊 24 hours, midnight to midnight\n🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦\n🟨 Daylight: 8h 59m (37%)\n🟦 Night: 15h 01m (63%)"
    )


def test_block_leaves_out_lights_the_date_lacks() -> None:
    assert (
        block(LONGYEARBYEN, "2026-06-10")
        == "📊 24 hours, midnight to midnight\n🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨\n🟨 Daylight: 24h 00m (100%)"
    )


def test_a_tied_cell_shows_the_brighter_light() -> None:
    with clock.use_zone("UTC"):
        day = clock.LocalDate.parse("2026-01-01", clock.zone("UTC"))
        hour = 3600
        t = {
            # One hour of twilight and one of daylight in the first cell, then the dark sky
            "segments": [
                (day.ts, day.ts + hour, "civil_twilight"),
                (day.ts + hour, day.ts + 2 * hour, "daylight"),
                (day.ts + 2 * hour, day.ts + 24 * hour, "dark"),
            ],
            "seconds": {"daylight": hour, "night": 23 * hour},
            "length": 24 * hour,
            "percent": {"daylight": 4, "night": 96},
        }
        assert format_hours_block(t, day).split("\n")[1] == "🟨" + "🟦" * 11


def test_a_light_that_fills_no_cell_most_shows_only_in_the_list() -> None:
    """Tromsø on Jan 16, 2027: 1h 15m of daylight fills no two-hour cell most."""
    lines = block((69.65, 18.96, "Europe/Oslo"), "2027-01-16").split("\n")
    assert lines[1] == "🟦" * 12
    assert lines[2].startswith("🟨 Daylight: 1h 15m")


def test_a_round_the_clock_period_counts_24_hours() -> None:
    """Solar noon to solar noon runs a few seconds over or under a day: it counts, and reads, as 24 hours."""
    assert span_length((0, 86430, "solar_noon", "solar_noon")) == 86400
    assert span_length((0, 86370, "solar_midnight", "solar_midnight")) == 86400
    assert span_length((0, 84000, "solar_noon", "sunrise")) == 84000


def test_polar_nights_read_24_hours_in_the_year() -> None:
    lat, lon, name = LONGYEARBYEN
    with clock.use_zone(name):
        nights = year_summary(Place(lat, lon), 2026, 1.0)["nights"]
    assert max(n for n in nights if n is not None) == 86400
