"""Every structured line of every recorded event description fits a calendar's event popover.

A data line that wraps breaks the reading, so each one is measured as macOS Calendar draws it: the sum
of each character's advance in the system font (widths.py, measured with CoreText), every digit at the
widest, so a line fits whatever the time of day. Summing ignores kerning and overestimates by a point
or so: the safe side. In macOS Calendar's popover (2026-12-01), "Moonless from 18:25 to moonrise 00:44"
(274.4 pt) fitted and "00 🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦 24" (296.4 pt) wrapped, so WIDTH is the width seen to
fit. Prose (a sentence ending in a full stop, or anything longer than a data line could be) may wrap.
"""

from __future__ import annotations

import re
import unicodedata

import pytest

from .cases import CASES
from .test_golden import bodies
from .widths import DIGIT, WIDTHS

WIDTH = 274.4
# Longer than this many characters, a line is a paragraph: a data line never comes close
PROSE = 60

_DESCRIPTION = re.compile(r"^DESCRIPTION:(.*?)\r\n(?! )", re.M | re.S)
# An alarm's description repeats the event's title, which the apps draw as a title
_ALARM = re.compile(r"BEGIN:VALARM\r\n.*?END:VALARM\r\n", re.S)


def glyphs(line: str) -> list[str]:
    """The characters as drawn: a variation selector or a combining mark goes with the one before it."""
    drawn: list[str] = []
    for ch in line:
        if drawn and (ch == "️" or unicodedata.combining(ch)):
            drawn[-1] += ch
        else:
            drawn.append(ch)
    return drawn


def points(line: str) -> float:
    """The line's width in macOS's system font at 15 pt. KeyError for a character widths.py lacks."""
    return sum(DIGIT if g in "0123456789" else WIDTHS[g] for g in glyphs(line))


def description_lines(ics: str) -> list[str]:
    """The lines of every event's DESCRIPTION, unfolded and unescaped."""
    lines = []
    for folded in _DESCRIPTION.findall(_ALARM.sub("", ics)):
        value = folded.replace("\r\n ", "")
        for escaped, plain in (("\\n", "\n"), ("\\,", ","), ("\\;", ";"), ("\\\\", "\\")):
            value = value.replace(escaped, plain)
        lines += value.split("\n")
    return lines


def is_prose(line: str) -> bool:
    return line.endswith(".") or len(line) > PROSE


def test_points() -> None:
    assert glyphs("☀️ Sun") == ["☀️", " ", "S", "u", "n"], "The weather sun with its variation selector is one emoji"
    assert points("🟦" * 12) == pytest.approx(252.0), "An emoji is 21 pt, 2.7 lowercase letters"
    assert points("00 🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦 24") > WIDTH, "The bar with hour labels wrapped in macOS Calendar"
    assert points("Year: 24h 00m –––––––––● 32h 32m") == pytest.approx(264.1, abs=0.1)
    # Digits all count at the widest, so the line seen to fit scores over its measured 274.4 pt
    assert points("Moonless from 18:25 to moonrise 00:44") == pytest.approx(278.9, abs=0.1)


@pytest.mark.parametrize("group", sorted({c.group for c in CASES}))
def test_description_lines_fit_a_popup(group: str) -> None:
    too_wide, unmeasured = set(), set()
    for body in bodies(group).values():
        if not body.startswith(b"BEGIN:VCALENDAR"):
            continue
        for line in description_lines(body.decode("utf-8")):
            if is_prose(line):
                continue
            try:
                if points(line) > WIDTH:
                    too_wide.add(line)
            except KeyError as missing:
                unmeasured.add(missing.args[0])
    assert not unmeasured, f"Measure these with `uv run python -m tests.golden.measure_widths`: {sorted(unmeasured)}"
    assert not too_wide, sorted(too_wide)
