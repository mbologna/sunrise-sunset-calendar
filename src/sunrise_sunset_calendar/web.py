"""The web page for generating subscription URLs."""

from __future__ import annotations

import hashlib
from functools import cache as memoize
from html import escape
from importlib import resources
from urllib.parse import quote

from . import cache
from .astronomy import sun_events
from .clock import LocalDate, format_local_time, use_zone, zone
from .formatting import format_hours_block, format_local, format_time
from .periods import day_timeline, solar_spans
from .place import Place
from .strings import STRINGS

DEFAULT_LAT = 41.9028
DEFAULT_LON = 12.4964
DEFAULT_TIMEZONE = "Europe/Rome"
DEFAULT_LAT_TEXT = "41.9028"
DEFAULT_LON_TEXT = "12.4964"
DEFAULT_PLACE = Place(DEFAULT_LAT, DEFAULT_LON)

_W = STRINGS["web"]
e = escape


def json_encode_strings(values: dict[str, str]) -> str:
    """json_encode() with JSON_HEX_TAG | JSON_HEX_AMP | JSON_UNESCAPED_UNICODE, for a flat dict."""

    def enc(text: str) -> str:
        out = ['"']
        for ch in text:
            code = ord(ch)
            if ch == '"':
                out.append('\\"')
            elif ch == "\\":
                out.append("\\\\")
            elif ch == "/":
                out.append("\\/")
            elif ch == "<":
                out.append("\\u003C")
            elif ch == ">":
                out.append("\\u003E")
            elif ch == "&":
                out.append("\\u0026")
            elif ch == "\b":
                out.append("\\b")
            elif ch == "\f":
                out.append("\\f")
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\r":
                out.append("\\r")
            elif ch == "\t":
                out.append("\\t")
            elif code < 0x20 or code in (0x2028, 0x2029):
                out.append(f"\\u{code:04x}")
            else:
                out.append(ch)
        out.append('"')
        return "".join(out)

    return "{" + ",".join(f"{enc(k)}:{enc(v)}" for k, v in values.items()) + "}"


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
        times = "".join(f"                {e(line)}<br>\n" for line in lines)

    out = [
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "\n"
        "<head>\n"
        '    <meta charset="utf-8">\n'
        '    <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f"    <title>{e(_W['title'])}</title>\n"
        f'    <link rel="stylesheet" href="{asset_url("styles.css")}">\n'
        "</head>\n"
        "\n"
        "<body>\n"
        '    <div class="container">\n'
        f"        <h1>{e(_W['heading'])}</h1>\n"
        "\n"
        '        <div class="info-box">\n'
        f"            <strong>{e(heading)}</strong><br>\n"
        '            <span id="time-display">\n' + times + "            </span>\n"
        "        </div>\n"
        "\n"
        "        "
    ]
    out.append("\n        ")
    if subscription_url is not None and webcal_url is not None:
        # Apple Calendar subscribes from a webcal:// link; Google adds a calendar from its own page,
        # given the feed's URL
        google = "https://calendar.google.com/calendar/render?cid=" + quote(webcal_url, safe="")
        out.append(
            '            <div class="success-box">\n'
            f"                <h3>{e(_W['generated'])}</h3>\n"
            '                <div class="subscribe-row">\n'
            f'                    <a class="subscribe" href="{e(webcal_url)}">{e(_W["subscribe_apple"])}</a>\n'
            f'                    <a class="subscribe" href="{e(google)}" target="_blank" rel="noopener">'
            f"{e(_W['subscribe_google'])}</a>\n"
            "                </div>\n"
            "\n"
            f'                <p class="spaced">{e(_W["copy_fallback"])}</p>\n'
            f'                <div class="url-display" id="webcal-url">{e(webcal_url)}</div>\n'
            '                <button class="copy-button" data-copy="webcal-url">'
            f"{e(_W['copy_url'])}</button>\n"
            f'                <p class="spaced help-text">{e(_W["https_version"])}</p>\n'
            f'                <div class="url-display" id="subscription-url">{e(subscription_url)}</div>\n'
            '                <button class="copy-button" data-copy="subscription-url">'
            f"{e(_W['copy_url'])}</button>\n"
            "\n"
            f'                <p class="spaced help-text">{e(_W["mac_without_safari"])} {e(_W["refresh_note"])}</p>\n'
            "            </div>\n"
            "        "
        )
    options = "".join(
        f'                        <option value="{e(tz)}"{" selected" if tz == DEFAULT_TIMEZONE else ""}>'
        f"{e(tz)}</option>\n                    "
        for tz in timezones
    )
    types = "".join(
        '                    <div class="checkbox-group">\n'
        f'                        <input type="checkbox" name="{name}" id="{name}"'
        f"{' checked' if name in ('civil', 'daynight') else ''}>\n"
        f'                        <label for="{name}">{e(label)}</label>\n'
        "                    </div>\n"
        "                "
        for name, label in _W["types"].items()
    )
    footer = "".join(
        f"                <strong>{e(heading)}</strong>\n                <p>{e(text)}</p>\n            "
        for heading, text in _W["footer"]
    )
    out.append(
        "\n"
        '        <div class="button-row">\n'
        f'            <button id="use-location" class="secondary">{e(_W["use_location"])}</button>\n'
        f'            <button id="show-address-search" class="secondary">{e(_W["search_address"])}</button>\n'
        "        </div>\n"
        '        <div id="location-status"></div>\n'
        "\n"
        '        <div id="address-search" hidden>\n'
        '            <div class="form-group">\n'
        f'                <label for="address-input">{e(_W["address"])}</label>\n'
        f'                <input type="text" id="address-input" placeholder="{e(_W["address_placeholder"])}">\n'
        '                <button id="geocode-address">'
        f"{e(_W['search_location'])}</button>\n"
        "            </div>\n"
        '            <div id="geocode-status"></div>\n'
        "        </div>\n"
        "\n"
        '        <form method="post" id="feed-form">\n'
        "            <hr>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="location">{e(_W["location"])}</label>\n'
        '                <input type="text" name="location" id="location" '
        f'placeholder="{e(_W["location_placeholder"])}">\n'
        f'                <div class="help-text">{e(_W["location_help"])}</div>\n'
        "            </div>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="lat">{e(_W["latitude"])} <span class="required">*</span></label>\n'
        '                <input type="number" name="lat" id="lat" step="0.000001" min="-90" max="90"\n'
        f'                    value="{DEFAULT_LAT_TEXT}" required>\n'
        f'                <div class="help-text">{e(_W["latitude_help"])}</div>\n'
        "            </div>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="lon">{e(_W["longitude"])} <span class="required">*</span></label>\n'
        '                <input type="number" name="lon" id="lon" step="0.000001" min="-180" max="180"\n'
        f'                    value="{DEFAULT_LON_TEXT}" required>\n'
        f'                <div class="help-text">{e(_W["longitude_help"])}</div>\n'
        "            </div>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="zone">{e(_W["timezone"])} <span class="required">*</span></label>\n'
        '                <select name="zone" id="zone" required>\n'
        "                    " + options + "                </select>\n"
        "            </div>\n"
        "\n"
        "            <hr>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <strong>{e(_W["event_types"])} <span class="required">*</span></strong>\n'
        f'                <div class="help-text event-types-help">{e(_W["event_types_help"])}</div>\n'
        "                " + types + "            </div>\n"
        "\n"
        "            <hr>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="rise_off">{e(_W["rise_offset"])}</label>\n'
        '                <input type="number" name="rise_off" id="rise_off" value="0" min="-1440" max="1440">\n'
        f'                <div class="help-text">{e(_W["offset_help"])}</div>\n'
        "            </div>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="set_off">{e(_W["set_offset"])}</label>\n'
        '                <input type="number" name="set_off" id="set_off" value="0" min="-1440" max="1440">\n'
        f'                <div class="help-text">{e(_W["offset_help"])}</div>\n'
        "            </div>\n"
        "\n"
        "            <hr>\n"
        "\n"
        '            <div class="form-group">\n'
        f'                <label for="description">{e(_W["note"])}</label>\n'
        '                <textarea name="description" id="description" rows="3"\n'
        f'                    placeholder="{e(_W["note_placeholder"])}"></textarea>\n'
        "            </div>\n"
        "\n"
        f'            <input type="submit" name="generate_url" value="{e(_W["submit"])}">\n'
        "        </form>\n"
        "\n"
        '        <div class="footer">\n'
        "            " + footer + "        </div>\n"
        "    </div>\n"
        "\n"
        # Data, not code: the Content-Security-Policy runs no inline script
        f'    <script type="application/json" id="strings">{json_encode_strings(_W["js"])}</script>\n'
        f'    <script src="{asset_url("script.js")}"></script>\n'
        "</body>\n"
        "\n"
        "</html>\n"
    )
    return "".join(out)
