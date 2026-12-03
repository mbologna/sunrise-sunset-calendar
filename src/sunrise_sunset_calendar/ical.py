"""iCalendar text: escaping and folding, events, and the feed's output as UTF-8."""

from __future__ import annotations

from collections.abc import Iterable


def ical_text_property(name: str, text: str) -> str:
    """A TEXT property line per RFC 5545: escaped, then folded at 75 octets.

    Folding never splits a multibyte UTF-8 character: a line ends before the
    first character that would take it past 75 octets, and each continuation
    line starts with a space.
    """
    # Backslashes first, so the escapes added below are not doubled
    text = text.replace("\\", "\\\\")
    text = text.replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")
    text = text.replace(",", "\\,").replace(";", "\\;")

    line = name + ":" + text
    data = line.encode("utf-8", "surrogateescape")
    n = len(data)
    if n <= 75:
        return line + "\r\n"
    parts = []
    start = 0
    room = 75
    while n - start > room:
        cut = start + room
        # Never cut inside a character: back up over UTF-8 continuation bytes
        while 0x80 <= data[cut] <= 0xBF:
            cut -= 1
        parts.append(data[start:cut])
        start = cut
        room = 74
    parts.append(data[start:])
    return b"\r\n ".join(parts).decode("utf-8", "surrogateescape") + "\r\n"


def ical_duration(seconds: int) -> str:
    """An iCalendar duration, in hours when whole."""
    return f"PT{seconds // 3600}H" if seconds % 3600 == 0 else f"PT{seconds}S"


def ical_trigger(seconds: int) -> str:
    """An alarm's offset from its event's start: a duration in hours or minutes when whole, negative before it."""
    sign = "-" if seconds < 0 else ""
    seconds = abs(seconds)
    # Zero as PT0S, the usual way to say "at the start"
    if seconds and seconds % 3600 == 0:
        return f"{sign}PT{seconds // 3600}H"
    if seconds and seconds % 60 == 0:
        return f"{sign}PT{seconds // 60}M"
    return f"{sign}PT{seconds}S"


def ical_alarm(trigger: int, description: str) -> str:
    """One VALARM, shown `trigger` seconds after the event starts (before it when negative)."""
    return (
        f"BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:{ical_trigger(trigger)}\r\n"
        + ical_text_property("DESCRIPTION", description)
        + "END:VALARM\r\n"
    )


def ical_event(
    uid: str, dates: list[str], summary: str, description: str, dtstamp: str, alarms: Iterable[int] = ()
) -> str:
    """One VEVENT, with an alarm for each trigger in `alarms`."""
    return (
        f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:{dtstamp}\r\n"
        + "\r\n".join(dates)
        + "\r\n"
        + ical_text_property("SUMMARY", summary)
        + ical_text_property("DESCRIPTION", description)
        + "TRANSP:TRANSPARENT\r\n"
        + "".join(ical_alarm(trigger, summary) for trigger in alarms)
        + "END:VEVENT\r\n"
    )


class Output:
    """Feed parts, each stored as UTF-8 bytes."""

    def __init__(self) -> None:
        self.parts: list[bytes] = []

    def append(self, text: str) -> None:
        self.parts.append(text.encode("utf-8", "surrogateescape"))

    def extend(self, texts: Iterable[str]) -> None:
        for text in texts:
            self.append(text)
