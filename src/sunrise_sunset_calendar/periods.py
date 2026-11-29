"""The periods of a solar day: daylight, the six twilights and the night."""

from __future__ import annotations

from .helpers import Span


def solar_spans(ev: dict, nxt: dict) -> dict[str, Span | None]:
    """Split one day into calendar periods, from morning astronomical twilight to night.

    When the sun never crosses one of a twilight's altitudes, solar noon or
    solar midnight stands in, so polar days and white nights yield
    continuous, well-ordered periods. Each period also names the instants
    that bound it: (start, end, start instant, end instant).
    """
    noon = ev["solar_noon"]
    # At a pole the year's one sunrise or sunset can come on the other side of noon: it bounds the
    # day's daylight, but not civil twilight, which keeps to its side
    sunrise = ev["sunrise"] if ev["sunrise"] is not None and ev["sunrise"] <= noon else None
    sunset = ev["sunset"] if ev["sunset"] is not None and ev["sunset"] >= noon else None
    crossings = (
        (-18.0, ev["astro_begin"], ev["astro_end"], "astronomical_dawn", "astronomical_dusk"),
        (-12.0, ev["nautical_begin"], ev["nautical_end"], "nautical_dawn", "nautical_dusk"),
        (-6.0, ev["civil_begin"], ev["civil_end"], "civil_dawn", "civil_dusk"),
        (0.0, sunrise, sunset, "sunrise", "sunset"),
    )

    spans: dict[str, Span | None] = {}
    for i, band in enumerate(("astronomical", "nautical", "civil")):
        low_alt, low_rise, low_set, low_dawn, low_dusk = crossings[i]
        high_alt, high_rise, high_set, high_dawn, high_dusk = crossings[i + 1]
        # A half-day that crosses neither altitude has the sun inside the band throughout, or never.
        # The halves are separate: the day a polar day or night starts or ends, only one crosses.
        in_band = ev["midnight_elevation"] > low_alt and ev["noon_elevation"] < high_alt
        if low_rise is None and high_rise is None:
            spans[f"morning_{band}"] = (noon - 43200, noon, "solar_midnight", "solar_noon") if in_band else None
        else:
            spans[f"morning_{band}"] = (
                low_rise if low_rise is not None else noon - 43200,
                high_rise if high_rise is not None else noon,
                "solar_midnight" if low_rise is None else low_dawn,
                "solar_noon" if high_rise is None else high_dawn,
            )
        if high_set is None and low_set is None:
            spans[f"evening_{band}"] = (noon, noon + 43200, "solar_noon", "solar_midnight") if in_band else None
        else:
            spans[f"evening_{band}"] = (
                high_set if high_set is not None else noon,
                low_set if low_set is not None else noon + 43200,
                "solar_noon" if high_set is None else high_dusk,
                "solar_midnight" if low_set is None else low_dusk,
            )

    daylight: Span | None = None
    if ev["sunrise"] is not None or ev["sunset"] is not None:
        # Without a sunrise (or a sunset) the sun is up from (or until) solar midnight
        daylight = (
            ev["sunrise"] if ev["sunrise"] is not None else noon - 43200,
            ev["sunset"] if ev["sunset"] is not None else noon + 43200,
            "sunrise" if ev["sunrise"] is not None else "solar_midnight",
            "sunset" if ev["sunset"] is not None else "solar_midnight",
        )
    elif ev["polar"] == "day":
        daylight = (noon - 43200, noon + 43200, "solar_midnight", "solar_midnight")

    # Night runs from astronomical dusk to the next astronomical dawn. On a day the sun stays
    # more than 18° below the horizon, solar noon stands in, so nights join up in polar night.
    def all_dark(e: dict) -> bool:
        return e["astro_begin"] is None and e["noon_elevation"] < -18

    night_start = ev["astro_end"] if ev["astro_end"] is not None else (noon if all_dark(ev) else None)
    night_end = nxt["astro_begin"] if nxt["astro_begin"] is not None else (nxt["solar_noon"] if all_dark(nxt) else None)
    night = (
        (
            night_start,
            night_end,
            "astronomical_dusk" if ev["astro_end"] is not None else "solar_noon",
            "astronomical_dawn" if nxt["astro_begin"] is not None else "solar_noon",
        )
        if night_start is not None and night_end is not None
        else None
    )
    spans["daylight"] = daylight
    spans["night"] = night
    return spans
