"""The web page for generating subscription URLs."""

from __future__ import annotations

import hashlib
import json
from functools import cache as memoize
from html import escape
from importlib import resources
from string import Template
from urllib.parse import quote

from . import cache
from .astronomy import sun_events
from .clock import LocalDate, format_local_time, use_zone, zone
from .formatting import format_hours_block, format_local, format_time
from .periods import day_timeline, solar_spans
from .place import Place
from .strings import STRINGS
from .timezones import single_clock_countries

DEFAULT_LAT = 41.9028
DEFAULT_LON = 12.4964
DEFAULT_TIMEZONE = "Europe/Rome"
DEFAULT_LAT_TEXT = "41.9028"
DEFAULT_LON_TEXT = "12.4964"
DEFAULT_PLACE = Place(DEFAULT_LAT, DEFAULT_LON)

_W = STRINGS["web"]
e = escape


def json_for_html(value: object) -> str:
    """JSON that a <script> block can hold: <, > and & as escapes, so the text can't close the block."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")


@memoize
def _template(name: str) -> Template:
    return Template(resources.files(__package__).joinpath("templates", name).read_text(encoding="utf-8"))


@memoize
def asset_url(name: str) -> str:
    """An asset's URL with a hash of its content: a new release's page never gets a cached old asset.

    Cloudflare keeps the assets at its edge for hours, so after a deploy the page could otherwise load
    the previous script, built for the previous page. The server ignores the query string.
    """
    digest = hashlib.sha256(resources.files(__package__).joinpath("assets", name).read_bytes()).hexdigest()
    return f"assets/{name}?v={digest[:12]}"


def render_page(
    now: int,
    timezones: list[str],
    subscription_url: str | None = None,
    webcal_url: str | None = None,
) -> str:
    """The page, with today in Rome as the feed shows it, and the generated calendar's links."""
    cache.reset()
    with use_zone(DEFAULT_TIMEZONE):
        day = LocalDate.today(zone(DEFAULT_TIMEZONE), now)
        today = sun_events(day, DEFAULT_PLACE)
        dark = solar_spans(today, sun_events(day.add_days(1), DEFAULT_PLACE))["dark"]
        heading = _W["today_heading"].format(format_local_time(now, _W["today_date_format"]))
        lines = [
            *format_hours_block(day_timeline(day, DEFAULT_PLACE), day).split("\n"),
            _W["today_sun"].format(format_time(today["sunrise"]), format_time(today["sunset"])),
            _W["today_light"].format(format_time(today["civil_begin"]), format_time(today["civil_end"])),
            _W["today_dark"].format(format_local(dark[0]), format_local(dark[1])) if dark else _W["today_no_dark"],
        ]
        times = "\n".join(f"                {e(line)}<br>" for line in lines)

    fields = {key: e(value) for key, value in _W.items() if isinstance(value, str)}
    ready = ""
    if subscription_url is not None and webcal_url is not None:
        # Apple Calendar subscribes from a webcal:// link; Google adds a calendar from its own page,
        # given the feed's URL
        google = "https://calendar.google.com/calendar/render?cid=" + quote(webcal_url, safe="")
        urls = {"webcal_url": e(webcal_url), "google_url": e(google), "subscription_url": e(subscription_url)}
        ready = _template("ready.html").substitute(fields | urls)
    options = "\n".join(
        f'                    <option value="{e(tz)}"{" selected" if tz == DEFAULT_TIMEZONE else ""}>{e(tz)}</option>'
        for tz in timezones
    )
    types = "\n".join(
        '                <div class="checkbox-group">\n'
        f'                    <input type="checkbox" name="{name}" id="{name}"'
        f"{' checked' if name in ('civil', 'daynight') else ''}>\n"
        f'                    <label for="{name}">{e(label)}</label>\n'
        "                </div>"
        for name, label in _W["types"].items()
    )
    alerts = {
        name: "\n".join(
            f'                    <option value="{e(value)}">{e(label)}</option>' for value, label in _W[name].items()
        )
        for name in ("sun_alert_options", "day_alert_options")
    }
    footer = "\n".join(
        f"            <strong>{e(heading)}</strong>\n            <p>{e(text)}</p>" for heading, text in _W["footer"]
    )
    return _template("page.html").substitute(
        fields,
        stylesheet=asset_url("styles.css"),
        script=asset_url("script.js"),
        today_title=e(heading),
        today_lines=times,
        ready=ready,
        default_lat=DEFAULT_LAT_TEXT,
        default_lon=DEFAULT_LON_TEXT,
        zone_options=options,
        types=types,
        **alerts,
        footer=footer,
        strings_json=json_for_html(_W["js"]),
        # For the script to pick the zone of a place from its country, where that is enough
        zones_json=json_for_html(single_clock_countries(LocalDate.today(zone(DEFAULT_TIMEZONE), now).year)),
    )
