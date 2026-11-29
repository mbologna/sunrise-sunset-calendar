"""A date's 24 hours: the periods that tile it, their shares, and the 📊 block that draws them."""

from __future__ import annotations

from itertools import pairwise

import pytest

from sunrise_sunset_calendar import clock
from sunrise_sunset_calendar.helpers import format_hours_block
from sunrise_sunset_calendar.periods import day_timeline, whole_percentages

MAPELLO = (45.7, 9.55, "Europe/Rome")
LONGYEARBYEN = (78.2232, 15.6267, "Arctic/Longyearbyen")
HELSINKI = (60.1699, 24.9384, "Europe/Helsinki")
# Solar noon near 13:45 on the clock in summer: a clock day reaches far into the next solar day
VIGO = (42.2406, -8.7207, "Europe/Madrid")


def timeline(place: tuple[float, float, str], date: str) -> tuple[dict, clock.LocalDate]:
    lat, lon, name = place
    with clock.use_zone(name):
        day = clock.LocalDate.parse(date, clock.zone(name))
        return day_timeline(day, lat, lon), day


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
        "night",
        "astronomical_twilight",
        "nautical_twilight",
        "civil_twilight",
        "daylight",
        "civil_twilight",
        "nautical_twilight",
        "astronomical_twilight",
        "night",
    ]
    assert t["percent"] == {"daylight": 37, "twilight": 15, "night": 48}


def test_dst_days_have_23_and_25_hours() -> None:
    assert sum(timeline(MAPELLO, "2026-03-29")[0]["seconds"].values()) == 23 * 3600
    assert sum(timeline(MAPELLO, "2026-10-25")[0]["seconds"].values()) == 25 * 3600
    assert block(MAPELLO, "2026-03-29").startswith("📊 23 hours\n")


def test_polar_extremes() -> None:
    assert timeline(LONGYEARBYEN, "2026-06-10")[0]["percent"] == {"daylight": 100, "twilight": 0, "night": 0}
    polar_night = timeline(LONGYEARBYEN, "2026-12-10")[0]
    assert polar_night["seconds"]["daylight"] == 0 and polar_night["seconds"]["night"] > 0
    assert timeline(HELSINKI, "2026-06-21")[0]["seconds"]["night"] == 0


def test_shares_add_up_to_100_within_a_point_of_exact() -> None:
    """9h 01m is 37.6% of the day: it reads 37% so that the three shares make 100, not 101."""
    assert whole_percentages({"daylight": 32460, "twilight": 12720, "night": 41220}) == {
        "daylight": 37,
        "twilight": 15,
        "night": 48,
    }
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
        "📊 24 hours\n"
        "00 ⬛⬛⬛🟦🟨🟨🟨🟨🟦⬛⬛⬛ 24\n"
        "🟨 Daylight · 8h 59m · 37%\n"
        "🟦 Twilight · 3h 33m · 15%\n"
        "⬛ Night · 11h 28m · 48%"
    )


def test_block_leaves_out_lights_the_date_lacks() -> None:
    assert (
        block(LONGYEARBYEN, "2026-06-10") == "📊 24 hours\n00 🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨🟨 24\n🟨 Daylight · 24h 00m · 100%"
    )


def test_a_tied_cell_shows_the_brighter_light() -> None:
    with clock.use_zone("UTC"):
        day = clock.LocalDate.parse("2026-01-01", clock.zone("UTC"))
        hour = 3600
        t = {
            # One hour of night and one of daylight in the first cell, then twilight
            "segments": [
                (day.ts, day.ts + hour, "night"),
                (day.ts + hour, day.ts + 2 * hour, "daylight"),
                (day.ts + 2 * hour, day.ts + 24 * hour, "civil_twilight"),
            ],
            "seconds": {"daylight": hour, "twilight": 22 * hour, "night": hour},
            "length": 24 * hour,
            "percent": {"daylight": 4, "twilight": 92, "night": 4},
        }
        assert format_hours_block(t, day).split("\n")[1] == "00 🟨" + "🟦" * 11 + " 24"


def test_a_light_the_date_has_always_gets_a_cell() -> None:
    """Tromsø on Jan 16, 2027: 1h 15m of daylight fills no two-hour cell most, but still shows."""
    bar = block((69.65, 18.96, "Europe/Oslo"), "2027-01-16").split("\n")[1]
    assert bar == "00 ⬛⬛⬛🟦🟦🟨🟦🟦🟦⬛⬛⬛ 24"
