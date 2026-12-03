"""All user-facing text for the Sun & Twilight Calendar.

Every event is a period, titled with its name (Civil dawn) or, for daylight
and night, with its length first. Descriptions don't repeat what the calendar already shows (the start
and end times), and explain each name through the period itself rather than
through the instants that bound it.

Edit this file to customise event text without touching the main code. The
placeholders are str.format() fields ({}, {:d}, {:02d}, positional {0});
date and time formats are templates over clock.format_fields().
"""

from __future__ import annotations

from typing import Literal, TypedDict

# The shape of STRINGS. Sections the code looks up by a computed key are
# plain mappings; sections that mix kinds of value are TypedDicts.


class MoonStrings(TypedDict):
    current: str
    rise: str
    set: str
    window: str
    from_set: str
    to_rise: str
    moonless_all: str
    moonless_none: str
    impact: dict[str, str]
    exact: str
    phase_at: str
    phase_now: str


class SeasonText(TypedDict):
    moment: str
    moment_names: dict[str, str]
    sun: dict[str, str]
    begins: str
    east_west: str
    daylight: str
    near_12: str
    longest_day: str
    shortest_day: str
    noon_highest: str
    noon_lowest: str
    noon_tropics: str
    noon_below: str


class DayFact(TypedDict):
    title: str
    lead: str


# The day facts with a title and a lead of their own
DayFactKind = Literal[
    "sunrise_latest",
    "sunrise_earliest",
    "sunset_earliest",
    "sunset_latest",
    "twelve_hours_rising",
    "twelve_hours_falling",
    "midnight_sun_begins",
    "midnight_sun_ends",
    "polar_night_begins",
    "polar_night_ends",
    "white_nights_begins",
    "white_nights_ends",
]


class Meteorological(TypedDict):
    title: str
    lead: str
    seasons: dict[int, str]
    opposite: dict[str, str]
    months: dict[int, str]
    marks: dict[str, str]


class HoursStrings(TypedDict):
    bar: str
    line: str
    cells: dict[str, str]
    names: dict[str, str]


class DayFacts(TypedDict):
    sunrise_latest: DayFact
    sunrise_earliest: DayFact
    sunset_earliest: DayFact
    sunset_latest: DayFact
    stable: str
    trend: dict[str, str]
    why: str
    twelve_hours_rising: DayFact
    twelve_hours_falling: DayFact
    midnight_sun_begins: DayFact
    midnight_sun_ends: DayFact
    polar_night_begins: DayFact
    polar_night_ends: DayFact
    white_nights_begins: DayFact
    white_nights_ends: DayFact
    meteorological: Meteorological


class WebStrings(TypedDict):
    title: str
    heading: str
    today_heading: str
    today_date_format: str
    today_sun: str
    today_light: str
    today_dark: str
    today_no_dark: str
    generated: str
    subscribe_apple: str
    subscribe_google: str
    copy_fallback: str
    copy_url: str
    https_version: str
    mac_without_safari: str
    refresh_note: str
    use_location: str
    search_address: str
    address: str
    address_placeholder: str
    search_location: str
    location: str
    location_placeholder: str
    location_help: str
    latitude: str
    latitude_help: str
    longitude: str
    longitude_help: str
    elevation: str
    elevation_help: str
    timezone: str
    zone_check: str
    event_types: str
    event_types_help: str
    types: dict[str, str]
    alerts: str
    alerts_help: str
    sun_alert: str
    sun_alert_options: dict[str, str]
    day_alert: str
    day_alert_options: dict[str, str]
    note: str
    note_placeholder: str
    submit: str
    footer: list[tuple[str, str]]
    js: dict[str, str]


class Strings(TypedDict):
    calendar_prodid: str
    calendar_name_format: str
    calendar_description_format: str
    place_named: str
    place_coordinates: str
    place_elevated: str
    formats: dict[str, str]
    none: str
    units: dict[str, str]
    date_range: str
    range_join: str
    summaries: dict[str, str]
    week_titles: dict[str, str]
    names: dict[str, str]
    instants: dict[str, str]
    headers: dict[str, str]
    hours: HoursStrings
    schedule: dict[str, str]
    labels: dict[str, str]
    clock: dict[str, str]
    year: dict[str, dict[str, str]]
    light: dict[str, str]
    comparisons: dict[str, str]
    about: dict[str, dict[str, str]]
    about_dynamic: dict[str, str]
    no_crossing: dict[str, str]
    supplemental: dict[str, str]
    schedule_names: dict[str, str]
    own_entry: dict[str, str]
    week: dict[str, str]
    # Northern-hemisphere emoji, southern-hemisphere emoji, name
    moon_phases: dict[str, tuple[str, str, str]]
    moon_phase_unknown: tuple[str, str, str]
    moon: MoonStrings
    moon_events: dict
    photo: dict
    seasons: dict[str, dict[str, str]]
    season_text: SeasonText
    day_facts: DayFacts
    location_facts: dict[str, str]
    errors: dict[str, str]
    web: WebStrings


STRINGS: Strings = {
    # Calendar metadata
    "calendar_prodid": "-//Sun & Twilight Calendar//EN",
    "calendar_name_format": "🌅 {} – Sun & Twilight",  # {} = location name, or coordinates
    "calendar_description_format": "Daylight, night, twilight and the moon for {0}, times in {1}, computed "
    "from NASA JPL's DE442 ephemeris.",  # {0} = place, {1} = time zone
    "place_named": "{0} ({1}, {2})",  # name, latitude, longitude
    "place_coordinates": "{1}, {2}",
    "place_elevated": "{0}, seen from {1} m above the horizon",  # place, metres
    # Date and time formats (templates over clock.format_fields())
    "formats": {
        "time": "{hour:02d}:{minute:02d}",
        "date_short": "{month_short} {day}",
        "datetime": "{weekday_short}, {month_short} {day}, {hour:02d}:{minute:02d}",
    },
    "none": "—",  # a time that does not occur today
    # Duration units: "9h 05m", "32m", "2m 05s", "45s"
    "units": {
        "hours_minutes": "{:d}h {:02d}m",
        "minutes": "{:d}m",
        "minutes_seconds": "{:d}m {:02d}s",
        "seconds": "{:d}s",
    },
    "date_range": "{} to {}",
    "range_join": " and from ",
    # Event titles
    "summaries": {
        # Dawn or dusk says morning or evening, since titles are often seen without their time slot
        # (agenda lists, notifications, search) and the emojis alone can't tell them apart. Titles
        # stay short so a month or week grid shows them whole.
        "morning_astronomical": "🌌 Astronomical dawn",
        "morning_nautical": "⚓ Nautical dawn",
        "morning_civil": "🌅 Civil dawn",
        "evening_civil": "🌇 Civil dusk",
        "evening_nautical": "⚓ Nautical dusk",
        "evening_astronomical": "🌌 Astronomical dusk",
        # The number first, so a cut-off title still shows it; the share is the 📊 block's, of the date
        "daylight": "🔆 {} daylight ({})",  # {} = length, share
        "night": "{} {} night ({})",  # {} = moon phase emoji, length, share
    },
    # Weekly summary titles, by daylight trend ({} = change over the week)
    "week_titles": {
        "increasing": "📈 {} more daylight this week",
        "decreasing": "📉 {} less daylight this week",
        "stable": "➡️ Daylight steady this week",
    },
    # Period names in running text ("About morning civil twilight")
    "names": {
        "morning_astronomical": "morning astronomical twilight",
        "morning_nautical": "morning nautical twilight",
        "morning_civil": "morning civil twilight",
        "evening_civil": "evening civil twilight",
        "evening_nautical": "evening nautical twilight",
        "evening_astronomical": "evening astronomical twilight",
        "daylight": "daylight",
        "night": "night",
    },
    # The sun's path sentence on days a twilight misses a boundary ("climbs … to sunrise")
    "instants": {
        "sunrise": "sunrise",
        "sunset": "sunset",
    },
    # Section headers. Each emoji means one thing in every event: 📊 the date's hours, ☀️ the sun,
    # 🔆 daylight, 🌙 night, the phase emoji the moon, 🕒 a schedule, 📷 photo light
    "headers": {
        "hours": "📊 {} hours, midnight to midnight",  # {} = the date's hours: 24, or 23 or 25 across a DST change
        # The numbers on the Daylight and Night events, headed by the period's name and when it runs:
        # "🌙 Night 16:39–07:43". No length: the night's, sunset to sunrise, would sit right under the 📊
        # block's night in the date, a minute apart
        "day_length": "🔆 Daylight",
        "night_length": "🌙 Night",
        "length_range": "{} {}–{}",  # header, start, end
        "about": "ℹ️ About",
        "moon": "{} Moon",  # {} = moon phase emoji
        "sun": "☀️ Sun",
        "light": "📷 Blue and golden hour",  # on the Daylight event
        # Schedules (times only, in time order)
        "today": "🕒 This morning",  # on the morning twilight carrying the daylight
        "tonight": "🕒 This evening",  # on the evening twilights
        "midday": "🕒 Today",  # on a golden hour around noon, the sun never climbing past 6°
        # On the Night event: this evening's twilights (without twilight events), the dark sky, and
        # tomorrow morning's twilights
        "night_schedule": "🕒 Tonight",
        "daylight_plain": "🔆 Day length",  # the daylight section of the weekly summary and the seasons
    },
    # The 📊 block: the date as two-hour cells from midnight to midnight, then the sun up (daylight) and
    # down (night)
    "hours": {
        "bar": "{}",  # the cells; the header says where they run, as hour labels would not fit
        "line": "{} {}: {} ({})",  # cell, name, length, share: "🟨 Daylight: 8h 59m (37%)"
        # Blue, not black, for the night: black vanishes on a dark-mode background, and yellow and blue
        # stay apart for most colour-blind readers. Yellow is faint on white (about 1.6:1), as every
        # yellow emoji is, but keeps about 3.4:1 against the blue beside it
        "cells": {"daylight": "🟨", "night": "🟦"},
        "names": {"daylight": "Daylight", "night": "Night"},
    },
    # Schedule entries: "06:37–06:49 📷 Blue hour", then an optional indented note
    "schedule": {
        "entry": "{} {}",  # time range, label
        "own": "👉 ",  # before the entry of the twilight whose event it is
        # Two no-break spaces: Google Calendar's web view collapses ordinary ones
        "indent": "\u00a0\u00a0",
        "until": "until {}",
        "from": "from {}",
        "all_day": "All day",
        "all_night": "All night",  # the dark sky of a polar night that is dark around the clock
    },
    # Data lines
    "labels": {
        "over_year": "Year: {}",  # today on a track from the year's shortest to its longest
        # An en dash, not "─": a box-drawing line is twice as wide, and the line wrapped in macOS Calendar
        "year_track": "–",
        "year_marker": "●",
        # Sunrise on the morning event nearest it, sunset on the evening one, both on the Daylight event:
        # the time, then how far it moved since yesterday ("Sunrise 07:40, 1m 13s later")
        "sunrise": "Sunrise {}",
        "sunset": "Sunset {}",
        "shifted": "{}, {}",  # the line, the move
        "sun_peak": "Noon {}, {:d}° high",
        "sun_low": "Lowest {}, {}",  # under the midnight sun
        "sun_low_up": "{:d}° high",
        "sun_low_skimming": "skimming the horizon",
        "sun_peak_skimming": "Noon {}, skimming the horizon",
        "sun_skimming_all_day": "The sun circles the sky skimming the horizon all day.",
        "midnight_sun": "Midnight sun: the sun doesn't set today.",
        "night_all_day": "Polar night: the sun stays below the horizon all day, so night lasts around the clock.",
        "good_for": "Good for: {}",
    },
    # How far sunrise or sunset moved on the clock since yesterday ("1m 11s later")
    "clock": {
        "later": "{} later",
        "earlier": "{} earlier",
        "same": "same as yesterday",
    },
    # Today among the year's days or nights: the shortest and longest (date, signed length,
    # percentage), then its rank
    "year": {
        "daylight": {
            "rank": "Longer than {} of {} days ({})",
            "shortest": "Shortest {}: {}",
            "longest": "Longest {}: {}",
            "is_shortest": "The shortest day of the year",
            "is_longest": "The longest day of the year",
        },
        "night": {
            "rank": "Longer than {} of {} nights ({})",
            "shortest": "Shortest {}: {}",
            "longest": "Longest {}: {}",
            "is_shortest": "The shortest night of the year",
            "is_longest": "The longest night of the year",
        },
    },
    # Blue hour (sun 6° to 4° below) and golden hour (4° below to 6° above)
    "light": {
        "blue": "Blue hour",
        "golden": "Golden hour",
        "all_day": "Golden hour all day: the sun stays between 4° below and 6° above the horizon.",
        # As notes in a twilight's schedule, on calendars without a Daylight event or events of their
        # own: blue hour under civil twilight, golden hour under the sunrise or sunset ("📷 Blue hour 06:46–06:58")
        "blue_entry": "📷 Blue hour",
        "golden_entry": "📷 Golden hour",
        "note_all_day": "📷 Golden hour all day: the sun stays between 4° below and 6° above the horizon.",
        # What the light does, on the events of their own
        "blue_note": "Deep, even blue sky",
        "golden_note": "Warm, low light, long shadows",
    },
    # Golden and blue hour as events of their own (photo=1): titles name their half of the day, like the
    # twilights, so a title seen without its time still says morning or evening
    "photo": {
        "titles": {
            "morning_blue": "🔵 Morning blue hour",
            "morning_golden": "🟠 Morning golden hour",
            "midday_golden": "🟠 Golden hour",
            "evening_golden": "🟠 Evening golden hour",
            "evening_blue": "🔵 Evening blue hour",
        },
        # In their schedules, with the titles' emoji
        "entries": {"blue": "🔵 Blue hour", "golden": "🟠 Golden hour"},
        # The sun's path through the period, opening About when it crosses both of its angles
        "path": {
            "morning_blue": "The sun climbs from 6° to 4° below the horizon.",
            "morning_golden": "The sun climbs from 4° below the horizon to 6° above.",
            "midday_golden": "The sun stays under 6° above the horizon all day.",
            "evening_golden": "The sun sinks from 6° above the horizon to 4° below.",
            "evening_blue": "The sun sinks from 4° to 6° below the horizon.",
        },
        "compass": ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"],
        # Under the moon's header: up all through the period, below the horizon, or its rise or set
        "moon_up": "Up, {:d}% lit",
        "moon_down": "Below the horizon",
        "about": {
            "blue": "The sun just below the horizon leaves only the sky's own blue light, deep and even, a match "
            "for city lights, if the weather allows. Good for: cityscapes and long exposures.",
            "golden": "The sun low enough for warm, directional light and long, soft shadows, if the weather "
            "allows. Good for: portraits and landscapes.",
        },
    },
    # Length comparisons, the change first: "1m 50s shorter than yesterday (−0.3%)"
    "comparisons": {
        "longer": "{} longer than {}",  # change, referent
        "shorter": "{} shorter than {}",
        "percent": "{} ({})",  # signed length, signed percentage
        "same": "Same length as {}",
        "yesterday": "yesterday",
        "last_night": "last night",
    },
    # What each period is, in plain language, in a sentence or two: the About section closes every
    # event, every day, so it stays short. 'angles' describes the sun's path on a normal day; when
    # solar noon or midnight stands in for a boundary, the about_dynamic 'path_*' sentence describes
    # that day's path instead.
    "about": {
        "morning_astronomical": {
            "angles": "The sun climbs from 18° to 12° below the horizon.",
            "text": "To the eye it is still night; under a dark sky a faint glow grows where the sun will rise, "
            "and the faintest stars and galaxies fade.",
            "good_for": "the last dark-sky observing.",
        },
        "morning_nautical": {
            "angles": "The sun climbs from 12° to 6° below the horizon.",
            "text": "The horizon appears while bright stars are still out, which sailors need for star sights; "
            "trees and buildings stand out as silhouettes.",
            "good_for": "bright planets and silhouette photos.",
        },
        "morning_civil": {
            "angles": "The sun climbs from 6° below the horizon to sunrise.",
            "text": "Under a clear sky there is enough light to be outdoors without lamps; colours return and "
            "streetlights switch off. Weather apps call its start first light.",
            "good_for": "early walks and runs.",
        },
        "evening_civil": {
            "angles": "The sun sinks from sunset to 6° below the horizon.",
            "text": "Under a clear sky there is enough light to be outdoors without lamps; colours fade and "
            "streetlights switch on. Weather apps call its end last light.",
            "good_for": "evening walks and the first bright planets.",
        },
        "evening_nautical": {
            "angles": "The sun sinks from 6° to 12° below the horizon.",
            "text": "The horizon stays visible while bright stars come out, and most tasks need a light. "
            "Satellites, still sunlit high up, are easy to spot.",
            "good_for": "bright stars, planets and satellites.",
        },
        "evening_astronomical": {
            "angles": "The sun sinks from 12° to 18° below the horizon.",
            "text": "Most people already see night, but the last glow leaves the horizon only as it ends; "
            "then, away from city lights, the faintest galaxies and the Milky Way can show.",
            "good_for": "setting up a telescope.",
        },
        "daylight": {
            "text": "Sunrise to sunset, while any part of the sun is above a flat, sea-level horizon; hills, "
            "buildings and your own height change what you see.",
            "text_elevated": "Sunrise to sunset, while any part of the sun is above a flat horizon seen from {} m "
            "up, which shows the sun earlier and keeps it later; hills and buildings change what you see.",
        },
        "night": {
            "text": "Sunset to sunrise, while the sun is below the horizon. The sky turns fully dark only once "
            "the sun is 18° down, after the evening twilights.",
        },
    },
    # Sentences that depend on the day
    "about_dynamic": {
        # The sun's path on a day when solar noon or midnight bounds the twilight
        "path_morning": "Today the sun climbs from {} to {}.",
        "path_evening": "Today the sun sinks from {} to {}.",
        "from_angle": "{:d}° below the horizon",
        "from_noon": "{:d}° below the horizon at solar noon, its highest today,",
        "from_noon_skimming": "just below the horizon at solar noon, its highest today,",
        "from_midnight": "{:d}° below the horizon at solar midnight, its lowest,",
        "from_midnight_skimming": "just below the horizon at solar midnight, its lowest,",
        "to_angle": "{:d}° below",
        "to_noon": "{:d}° below at solar noon, its highest today",
        "to_noon_skimming": "just below the horizon at solar noon, its highest today",
        "to_midnight": "{:d}° below at solar midnight, its lowest tonight",
        "to_midnight_skimming": "just below the horizon at solar midnight, its lowest tonight",
        "polar_night": "Polar night: ",
        # What the photo-light times mean, on the Daylight event or the twilights noting them
        "light": "Blue hour (sun 6° to 4° below) and golden hour (4° below to 6° above) are photographers' "
        "rules of thumb: a deep, even blue sky and warm, low light, if the weather allows.",
    },
    # When the sun stays below the horizon all day (polar night), solar noon bounds the night
    "no_crossing": {
        "night_from_noon": "The sun stays below the horizon all day today, so this night starts at solar noon.",
        "night_to_noon": "The sun stays below the horizon all day tomorrow, so this night lasts until solar noon.",
    },
    # How each twilight changes the sky between its start and its end: its note in a schedule. Civil
    # twilight runs from first light to sunrise and from sunset to last light (sun 6° below), as weather
    # apps use the terms; "_unbounded" is a civil twilight that never gets 6° down (solar midnight bounds
    # it), so it has no first or last light.
    "supplemental": {
        "morning_astronomical": "Full dark gives way to a faint glow",
        "morning_nautical": "Horizon appears as stars fade",
        "morning_civil": "No lamps needed from first light",
        "evening_civil": "No lamps needed until last light",
        "evening_nautical": "Horizon fades as more stars appear",
        "evening_astronomical": "The last glow fades to full dark",
        "morning_civil_unbounded": "Enough light without lamps",
        "evening_civil_unbounded": "Enough light without lamps",
        "dark": "The sky at its darkest",  # the dark sky, in the night's schedule
    },
    # The twilights in a schedule, whose header already says the part of the day
    "schedule_names": {
        "morning_astronomical": "🌌 Astronomical",
        "morning_nautical": "⚓ Nautical",
        "morning_civil": "🌅 Civil",
        "evening_civil": "🌇 Civil",
        "evening_nautical": "⚓ Nautical",
        "evening_astronomical": "🌌 Astronomical",
        "dark": "✨ Dark sky",  # astronomical night: the sun more than 18° below the horizon
        # The moment a twilight schedule leads to or starts from; not 🌅 or 🌇, which mark civil twilight
        "sunrise": "☀️ Sunrise",
        "sunset": "☀️ Sunset",
    },
    # A twilight in its own event's schedule: after how it changes the sky, where its light is. The
    # next entry says what ends it, and its About what it is
    "own_entry": {
        "light_morning": "Light grows in the {} ({:d}°)",  # compass point, azimuth of today's sunrise
        "light_evening": "Light lingers in the {} ({:d}°)",  # of today's sunset
    },
    # The weekly summary, Sunday to Saturday
    "week": {
        "range": "Sunday → Saturday",
        "sunrise": "Sunrise {} → {}",
        "sunset": "Sunset {} → {}",
        "daylight": "{} → {}",  # Sunday's length, Saturday's
    },
    # Moon phase emojis (as seen from the northern hemisphere, then the southern) and
    # names, keyed by the names the astronomy code uses. South of the equator the
    # moon looks mirrored: a waxing crescent is lit on the left.
    "moon_phases": {
        "New Moon": ("🌑", "🌑", "New Moon"),
        "Waxing Crescent": ("🌒", "🌘", "Waxing Crescent"),
        "First Quarter": ("🌓", "🌗", "First Quarter"),
        "Waxing Gibbous": ("🌔", "🌖", "Waxing Gibbous"),
        "Full Moon": ("🌕", "🌕", "Full Moon"),
        "Waning Gibbous": ("🌖", "🌔", "Waning Gibbous"),
        "Last Quarter": ("🌗", "🌓", "Last Quarter"),
        "Waning Crescent": ("🌘", "🌒", "Waning Crescent"),
    },
    "moon_phase_unknown": ("🌙", "🌙", "Moon"),
    # Moon
    "moon": {
        "current": "{}, {:d}% lit",  # phase name, illumination
        # The moon rising or setting during the night
        "rise": "Moonrise {}",
        "set": "Moonset {}",
        # The parts of the dark sky without the moon (twilight brightens the rest of the night anyway),
        # each naming the moonset or moonrise that bounds it: "Moonless from 18:25 to rise 00:44"
        "window": "Moonless from {} to {}",  # start, end
        "from_set": "set {}",  # short: "moonset … to moonrise …" would not fit a popup line
        "to_rise": "rise {}",
        "moonless_all": "Moonless sky: all the dark hours",
        "moonless_none": "Moonless sky: none, moon up",
        # How much the moon brightens the sky while up, by illumination (under 25%, up to 75%, above)
        "impact": {
            "dark": "Too thin to brighten the sky much.",
            "partial": "While up, it washes out the faintest stars.",
            "bright": "While up, it hides all but the brighter stars: a night for the moon itself.",
        },
        "exact": "{} at {}",  # phase name, time: on the night a principal phase happens, on its own line
        "phase_at": "{}: {}",  # phase name, date (weekly summary)
        "phase_now": "{}",  # phase name, when no principal phase falls in the week
    },
    # The moon's own events (moon=1): an all-day event for each principal phase and each lunar eclipse
    # that can be seen from the place
    "moon_events": {
        "title": "{} {}",  # emoji, phase name
        "moment": "{} at {}, {:d}% lit",  # phase name, time, illumination
        # A full moon nearer than 360,000 km or farther than 405,000 km
        "supermoon": "Supermoon, {:,} km away",
        "supermoon_size": "It looks {:d}% larger than an average full moon.",
        "micromoon": "Micromoon, {:,} km away",
        "micromoon_size": "It looks {:d}% smaller than an average full moon.",
        "blue_moon": "A blue moon: the month's second full moon.",
        "about": {
            "New Moon": "The moon between the Earth and the sun, its lit side turned away: up by day and "
            "unseen, it leaves the nights around it the darkest of the month.",
            "First Quarter": "Half lit and growing, the moon is up through the afternoon and evening and sets "
            "around midnight.",
            "Full Moon": "The moon opposite the sun: up all night, it rises around sunset and sets around "
            "sunrise, and lights the landscape enough to walk by.",
            "Last Quarter": "Half lit and shrinking, the moon rises around midnight and stays up through the morning.",
        },
        "eclipse_titles": {"Partial": "🌘 Partial lunar eclipse", "Total": "🔴 Total lunar eclipse"},
        "eclipse_greatest": "Greatest at {}, moon {:d}° up",  # time, the moon's altitude
        "eclipse_partial": "{:d}% of the moon in Earth's shadow",
        "eclipse_total": "The whole moon in Earth's shadow",
        "eclipse_about": {
            "Partial": "The full moon passes through the edge of the Earth's shadow, which takes a dark bite "
            "out of it. No eye protection needed.",
            "Total": "The full moon passes wholly into the Earth's shadow and turns a dim copper red, lit only "
            "by sunlight bent through the Earth's atmosphere. No eye protection needed.",
        },
    },
    # Equinoxes and solstices, named by the season they start at the feed's location
    "seasons": {
        "spring_equinox": {"title": "🌱 Spring equinox", "season": "Spring"},
        "summer_solstice": {"title": "☀️ Summer solstice", "season": "Summer"},
        "autumn_equinox": {"title": "🍂 Autumn equinox", "season": "Autumn"},
        "winter_solstice": {"title": "❄️ Winter solstice", "season": "Winter"},
    },
    "season_text": {
        "moment": "The {} is at {}.",  # event name, local time
        "moment_names": {
            "march_equinox": "March equinox",
            "june_solstice": "June solstice",
            "september_equinox": "September equinox",
            "december_solstice": "December solstice",
        },
        "sun": {
            "march_equinox": "The sun is directly over the equator, heading north.",
            "june_solstice": "The sun is directly over the Tropic of Cancer, its farthest point north.",
            "september_equinox": "The sun is directly over the equator, heading south.",
            "december_solstice": "The sun is directly over the Tropic of Capricorn, its farthest point south.",
        },
        "begins": "Astronomical {} begins.",  # season, lowercase
        "east_west": "The sun rises almost due east and sets almost due west.",
        "daylight": "Today: {}",
        "near_12": "A few minutes over 12 hours, so day and night are not quite equal today: sunrise and "
        "sunset count the sun's top edge, and the air bends its light over the horizon.",
        "longest_day": "The longest day: {}",
        "shortest_day": "The shortest day: {}",
        # After the noon line ("Noon 12:10, 21° high"), what makes the solstice's noon special
        "noon_highest": "The highest noon sun of the year",
        "noon_lowest": "The lowest noon sun of the year",
        "noon_tropics": "In the tropics the sun is highest on two other days of the year, when it passes "
        "straight overhead.",
        "noon_below": "The sun stays {:d}° below the horizon even at noon.",
    },
    # All-day events for days when something changes, each told on its own day
    "day_facts": {
        "sunrise_latest": {
            "title": "🌅 Sunrises start getting earlier",
            "lead": "Sunrise at {} is the latest it gets for months: from tomorrow, sunrises slowly get earlier.",
        },
        "sunrise_earliest": {
            "title": "🌅 Sunrises start getting later",
            "lead": "Sunrise at {} is the earliest it gets for months: from tomorrow, sunrises slowly get later.",
        },
        "sunset_earliest": {
            "title": "🌇 Sunsets start getting later",
            "lead": "Sunset at {} is the earliest it gets for months: from tomorrow, sunsets slowly get later.",
        },
        "sunset_latest": {
            "title": "🌇 Sunsets start getting earlier",
            "lead": "Sunset at {} is the latest it gets for months: from tomorrow, sunsets slowly get earlier.",
        },
        "stable": "It moves by less than a minute over about {:d} days around today, so the change is slow at first.",
        # What the day length is doing meanwhile, when it moves against the clock times (turning point, trend)
        "trend": {
            "sunset_earliest": "The days still get shorter for a while: sunrises are getting later faster "
            "than sunsets.",
            "sunrise_earliest": "The days still get longer for a while: sunsets are getting later faster "
            "than sunrises.",
            "sunrise_latest": "The days are already getting longer: sunsets are getting later faster than sunrises.",
            "sunset_latest": "The days are already getting shorter: sunrises are getting later faster than sunsets.",
        },
        "why": "Sunrise and sunset don't turn around together with the day length: the moment the sun is highest "
        "drifts over a range of about half an hour through the year, which shifts both.",
        "twelve_hours_rising": {
            "title": "⚖️ 12 hours of daylight",
            "lead": "Daylight is {} today, the closest it gets to 12 hours, and the days are getting longer. "
            "This happens before the spring equinox, not on it: sunrise and sunset count the sun's top edge, "
            "and the air bends its light over the horizon, which adds a few minutes of daylight.",
        },
        "twelve_hours_falling": {
            "title": "⚖️ 12 hours of daylight",
            "lead": "Daylight is {} today, the closest it gets to 12 hours, and the days are getting shorter. "
            "This happens after the autumn equinox, not on it: sunrise and sunset count the sun's top edge, "
            "and the air bends its light over the horizon, which adds a few minutes of daylight.",
        },
        "midnight_sun_begins": {
            "title": "☀️ Midnight sun begins",
            "lead": "The sun stays above the horizon around the clock, for about {:d} days.",
        },
        "midnight_sun_ends": {
            "title": "🌇 The sun sets again",
            "lead": "The first sunset after about {:d} days of midnight sun.",
        },
        "polar_night_begins": {
            "title": "🌑 Polar night begins",
            "lead": "The sun stays below the horizon all day, for about {:d} days.",
        },
        "polar_night_ends": {
            "title": "🌅 The sun rises again",
            "lead": "The first sunrise after about {:d} days of polar night.",
        },
        "white_nights_begins": {
            "title": "🌌 Nights stop getting fully dark",
            "lead": "From tonight the sun doesn't get 18° below the horizon even at midnight, so the sky never "
            "gets fully dark, for about {:d} nights.",
        },
        "white_nights_ends": {
            "title": "🌌 Fully dark nights return",
            "lead": "Tonight the sun gets 18° below the horizon again, for the first time in about {:d} nights: "
            "the sky turns fully dark again.",
        },
        "meteorological": {
            "title": "🌡️ Meteorological {} begins",  # season, lowercase
            "lead": "Meteorologists count {0} as {1}: whole months that follow the year's temperature cycle "
            "and keep seasonal statistics comparable. Astronomical {0}, set by the sun, begins at the {2}.",
            # Northern-hemisphere season starting on the 1st of each month (south: the opposite season)
            "seasons": {3: "spring", 6: "summer", 9: "autumn", 12: "winter"},
            "opposite": {"spring": "autumn", "summer": "winter", "autumn": "spring", "winter": "summer"},
            "months": {
                3: "March, April and May",
                6: "June, July and August",
                9: "September, October and November",
                12: "December, January and February",
            },
            "marks": {"spring": "equinox", "summer": "solstice", "autumn": "equinox", "winter": "solstice"},
        },
    },
    # Facts about the location, in the calendar description
    "location_facts": {
        "range": "Daylight here ranges from {} ({}) to {} ({}) over the year.",
        "midnight_sun": "Midnight sun from {}.",
        "polar_night": "Polar night from {}.",
        "white_nights": "From {} the sun never gets 18° below the horizon, so the night never gets fully dark.",
    },
    # Responses of the HTTP entry point
    "errors": {
        "missing_token": "Error: set the AUTH_TOKEN environment variable",  # nosec B105: an error message, not a credential
        "invalid_token": "Invalid authentication token",  # nosec B105: an error message, not a credential
    },
    # Web page for generating subscription URLs
    "web": {
        "title": "Sun & Twilight Calendar",
        "heading": "🌅 Sun & Twilight Calendar",
        # A preview of today in Rome, in the feed's own words: its 📊 block, then the sun's times
        "today_heading": "Today in Rome: {}",  # {} = the date
        "today_date_format": "{weekday}, {month_name} {day}, {year}",
        "today_sun": "🌅 Sunrise {}, 🌇 Sunset {}",
        "today_light": "First light {}, last light {}",
        "today_dark": "✨ Dark sky {}–{}",
        "today_no_dark": "✨ No dark sky tonight",
        # The generated calendar: one-tap subscribe links first, the URL to copy for any other app
        "generated": "✅ Your calendar is ready",
        "subscribe_apple": "📅 Subscribe in Apple Calendar",  # a webcal:// link: iPhone, iPad, Mac
        "subscribe_google": "📅 Add to Google Calendar",
        "copy_fallback": "Or copy the URL into any calendar app:",
        "copy_url": "📋 Copy URL",
        "https_version": "For an app that doesn't take webcal:// links:",
        "mac_without_safari": "On a Mac, Calendar's File › New Calendar Subscription takes the URL too.",
        "refresh_note": "Calendar apps refresh subscriptions on their own schedule: Google every few hours to a "
        "day, Apple as set in its Calendar settings.",
        "use_location": "📍 Use my current location",
        "search_address": "🔍 Search for an address",
        "address": "Address",
        "address_placeholder": "e.g. Rome, Italy",
        "search_location": "Search",
        "location": "Location name",
        "location_placeholder": "e.g. Rome",
        "location_help": 'Calendar name: "🌅 Your location – Sun & Twilight"',
        "latitude": "Latitude",
        "latitude_help": "Decimal degrees, e.g. 41.9028",
        "longitude": "Longitude",
        "longitude_help": "Decimal degrees, e.g. 12.4964",
        "elevation": "Height above the horizon (metres)",
        "elevation_help": "How far you look down on the horizon: about 30 from a tenth floor or a sea cliff. "
        "Leave 0 on flat land, however high: a plain at 500 m sees a level horizon. Higher up, "
        "the sun rises earlier and sets later.",
        "timezone": "Time zone",
        "zone_check": "⚠️ This country has more than one time zone: pick the one this place uses.",
        "event_types": "Event types",
        "event_types_help": "💡 Each twilight adds a morning and an evening event. The times of types you "
        "leave out are still listed in the notes of the others.",
        "types": {
            "civil": "🌅 Civil twilight: the sun between 6° below the horizon and sunrise, and between "
            "sunset and 6° below",
            "nautical": "⚓ Nautical twilight: the sun 6° to 12° below the horizon, morning and evening",
            "astro": "🌌 Astronomical twilight: the sun 12° to 18° below the horizon, morning and evening",
            "daynight": "🔆🌙 Daylight & night: sunrise to sunset, and sunset to sunrise (with day length, the "
            "moon and a weekly summary)",
            "moon": "🌕 Moon: the four principal phases with moonrise and moonset, supermoons, blue moons, "
            "and the lunar eclipses you can see",
            "photo": "📷 Golden and blue hour: the low, warm light and the deep blue sky around sunrise and "
            "sunset, morning and evening",
        },
        # Alerts: the select's values are the URL's alert and dayalert parameters, in minutes
        "alerts": "Alerts",
        "alerts_help": "🔔 Subscribed events can't be edited, so their alerts come from here. Apple Calendar "
        "shows them unless the subscription's Remove Alerts setting is on; Google Calendar ignores them.",
        "sun_alert": "Before sunrise and sunset",
        "sun_alert_options": {
            "": "No alert",
            "15": "15 minutes before",
            "30": "30 minutes before",
            "45": "45 minutes before",
            "60": "1 hour before",
        },
        "day_alert": "On all-day events: solstices, seasons, moon phases",
        "day_alert_options": {
            "": "No alert",
            "540": "On the day at 9:00",
            "-900": "The day before at 9:00",
            "-360": "The day before at 18:00",
        },
        "note": "Custom note (optional)",
        "note_placeholder": "Added to daylight and night events",
        "submit": "Generate subscription URL",
        "footer": [
            (
                "How it is calculated",
                "The sun and the moon come from NASA JPL's DE442 ephemeris, through the skyfield "
                "library. Sunrise, sunset, moonrise and moonset allow for refraction.",
            ),
            (
                "Twilight",
                "Civil: from 6° below the horizon to sunrise or sunset, enough light to be outdoors "
                "without lamps. Nautical: 6° to 12° below, the horizon visible at sea while bright stars are "
                "out. Astronomical: 12° to 18° below, the last trace of sunlight before full darkness.",
            ),
            (
                "Tip",
                "Choose only Daylight & night for an uncluttered calendar: the Night event still lists "
                "every twilight time.",
            ),
        ],
        # Messages shown by assets/script.js
        "js": {
            "enter_address": "Please enter an address.",
            "searching": "Searching…",
            "found": "✓ Location found: ",
            "not_found": "✗ Location not found",
            "search_error": "✗ Error searching for the location",
            "no_geolocation": "Your browser does not support geolocation.",
            "located": "✓ Location found",
            "locate_failed": "Unable to get your location: ",
            "permission_denied": "permission denied.",
            "unavailable": "location unavailable.",
            "timeout": "the request timed out.",
            "select_type": "Please select at least one event type.",
            "copied": "✓ Copied",
            "copy_failed": "Failed to copy: ",
        },
    },
}
