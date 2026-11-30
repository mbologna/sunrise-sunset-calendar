"""The time zones the feed accepts, and where zone.tab places them."""

from __future__ import annotations

import pytest

from sunrise_sunset_calendar.timezones import parse_iso6709, timezone_identifiers, zone_locations


def test_minutes_and_seconds() -> None:
    assert parse_iso6709("+4154+01229") == pytest.approx((41.9, 12.4833), abs=1e-4)
    assert parse_iso6709("+404251-0740023") == pytest.approx((40.7142, -74.0064), abs=1e-4)
    assert parse_iso6709("-3352+15113") == pytest.approx((-33.8667, 151.2167), abs=1e-4)


@pytest.mark.parametrize("text", ["", "4154+01229", "+4154+0122", "+4154+01229x"])
def test_malformed_coordinates(text: str) -> None:
    with pytest.raises(ValueError):
        parse_iso6709(text)


def test_every_accepted_zone_but_utc_has_a_place() -> None:
    located = {name for name, *_ in zone_locations()}
    assert set(timezone_identifiers()) - located == {"UTC"}
    assert ("Europe/Rome", "IT") in {(name, country) for name, country, *_ in zone_locations()}
