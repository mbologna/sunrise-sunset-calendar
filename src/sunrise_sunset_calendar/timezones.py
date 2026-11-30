"""The time zones a feed accepts: every zone in the tz database's zone.tab, plus UTC.

The list is read from the pinned tzdata package, the same database the feed's times use. zone.tab
also gives each zone's country and the place it is named after, which the page uses to pick the
zone of a place.
"""

from __future__ import annotations

import re
from functools import cache
from importlib import resources

# ±DDMM±DDDMM or ±DDMMSS±DDDMMSS, as zone.tab writes coordinates
_ISO6709 = re.compile(r"([+-])(\d{2})(\d{2})(\d{2})?([+-])(\d{3})(\d{2})(\d{2})?")


def parse_iso6709(text: str) -> tuple[float, float]:
    """Latitude and longitude in degrees from zone.tab's coordinates: "+4154+01229" is 41.9, 12.483."""
    match = _ISO6709.fullmatch(text)
    if match is None:
        raise ValueError(text)
    lat_sign, lat_d, lat_m, lat_s, lon_sign, lon_d, lon_m, lon_s = match.groups()

    def degrees(sign: str, d: str, m: str, s: str | None) -> float:
        value = int(d) + int(m) / 60 + int(s or 0) / 3600
        return -value if sign == "-" else value

    return degrees(lat_sign, lat_d, lat_m, lat_s), degrees(lon_sign, lon_d, lon_m, lon_s)


@cache
def zone_locations() -> list[tuple[str, str, float, float]]:
    """Each zone of zone.tab: its name, its country (ISO 3166 code), and where its named place is."""
    tab = resources.files("tzdata").joinpath("zoneinfo", "zone.tab").read_text(encoding="utf-8")
    zones = []
    for line in tab.splitlines():
        if line and not line.startswith("#"):
            country, coordinates, name = line.split("\t")[:3]
            zones.append((name, country, *parse_iso6709(coordinates)))
    return sorted(zones)


@cache
def timezone_identifiers() -> list[str]:
    return sorted({name for name, *_ in zone_locations()} | {"UTC"})


@cache
def timezone_set() -> frozenset[str]:
    return frozenset(timezone_identifiers())
