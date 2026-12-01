"""The time zones the feed accepts, and the countries whose zone the page can pick."""

from __future__ import annotations

from sunrise_sunset_calendar.timezones import single_clock_countries, timezone_identifiers, zone_countries


def test_every_accepted_zone_but_utc_has_a_country() -> None:
    assert set(timezone_identifiers()) - {name for name, _ in zone_countries()} == {"UTC"}


def test_a_country_with_one_clock_gives_its_main_zone() -> None:
    countries = single_clock_countries(2026)
    assert countries["IT"] == "Europe/Rome"
    # Twelve zones, one clock: the first in zone.tab, its main one
    assert countries["AR"] == "America/Argentina/Buenos_Aires"
    # Germany's Busingen keeps Berlin's clock
    assert countries["DE"] == "Europe/Berlin"


def test_a_country_with_several_clocks_is_left_to_the_user() -> None:
    countries = single_clock_countries(2026)
    # Several mainland zones, and zones on islands (the Canaries, the Azores) or in Xinjiang
    for country in ("US", "CA", "RU", "AU", "BR", "MX", "ES", "PT", "CN"):
        assert country not in countries, country
