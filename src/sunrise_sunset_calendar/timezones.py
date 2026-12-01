"""The time zones a feed accepts: every zone in the tz database's zone.tab, plus UTC.

The list is read from the pinned tzdata package, the same database the feed's times use. zone.tab
also gives each zone's country, which the page uses to pick the zone of a place when its country
keeps one clock.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import cache
from importlib import resources
from zoneinfo import ZoneInfo


@cache
def zone_countries() -> list[tuple[str, str]]:
    """Each zone of zone.tab with its country (ISO 3166 code), in the file's order: a country's main
    zone first."""
    tab = resources.files("tzdata").joinpath("zoneinfo", "zone.tab").read_text(encoding="utf-8")
    return [
        (line.split("\t")[2], line.split("\t")[0]) for line in tab.splitlines() if line and not line.startswith("#")
    ]


@cache
def timezone_identifiers() -> list[str]:
    return sorted({name for name, _ in zone_countries()} | {"UTC"})


@cache
def timezone_set() -> frozenset[str]:
    return frozenset(timezone_identifiers())


@cache
def single_clock_countries(year: int) -> dict[str, str]:
    """The countries whose zones all keep the same clock from year through the two after it, the years a
    feed made then covers, each with its main zone: there the country alone tells the zone.

    Elsewhere (the United States, Russia, Australia, Spain with the Canaries...) it takes the place's
    exact position, so the page leaves the choice to the user.
    """
    start = datetime(year, 1, 1, 12, tzinfo=UTC)
    # Midday UTC every day: a different offset, or the clocks changing on another date, shows
    days = [start + timedelta(days=d) for d in range(3 * 366)]
    zones: dict[str, list[str]] = {}
    for name, country in zone_countries():
        zones.setdefault(country, []).append(name)

    def clock(name: str) -> tuple:
        tz = ZoneInfo(name)
        return tuple(day.astimezone(tz).utcoffset() for day in days)

    return {
        country: names[0]
        for country, names in zones.items()
        if len(names) == 1 or len({clock(name) for name in names}) == 1
    }
