"""Measure the characters of the recorded descriptions' data lines as macOS Calendar draws them.

    uv run python -m tests.golden.measure_widths

macOS only: asks CoreText, through osascript, for each character's advance in the system font at
15 pt, and writes widths.py for test_width.py. Run it after recording the corpus when a description
gains a character the table lacks; test_width.py names it.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .cases import CASES
from .test_golden import bodies
from .test_width import description_lines, glyphs, is_prose

DIGITS = "0123456789"

# JavaScript for Automation: reads a JSON list of strings, prints their widths
_MEASURE = """
ObjC.import('AppKit');
const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
const strings = JSON.parse($.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding).js);
const font = $.NSFont.systemFontOfSize(15);
const attributes = $.NSDictionary.dictionaryWithObjectForKey(font, $.NSFontAttributeName);
JSON.stringify(strings.map(s => $(s).sizeWithAttributes(attributes).width));
"""

_HEADER = '''"""Advance widths in points of the characters in description data lines, in macOS's system font at 15 pt,
as CoreText measures them. Written by measure_widths.py; don't edit by hand."""

# Every digit counts as the widest, so a line fits whatever the time of day
DIGIT = {digit}
WIDTHS: dict[str, float] = {{
'''


def _literal(drawn: str) -> str:
    """A Python string literal in the formatter's style; the no-break space escaped so it shows."""
    return json.dumps(drawn, ensure_ascii=False).replace("\u00a0", "\\xa0")


def main() -> None:
    drawn = set(DIGITS)
    for group in sorted({c.group for c in CASES}):
        for body in bodies(group).values():
            if body.startswith(b"BEGIN:VCALENDAR"):
                for line in description_lines(body.decode("utf-8")):
                    if not is_prose(line):
                        drawn.update(glyphs(line))
    chars = sorted(drawn)
    result = subprocess.run(
        ["osascript", "-l", "JavaScript", "-e", _MEASURE],
        input=json.dumps(chars),
        capture_output=True,
        text=True,
        check=True,
    )
    widths = dict(zip(chars, json.loads(result.stdout), strict=True))
    digit = max(widths.pop(d) for d in DIGITS)
    rows = "".join(f"    {_literal(g)}: {round(w, 2)},\n" for g, w in widths.items())
    path = Path(__file__).with_name("widths.py")
    path.write_text(_HEADER.format(digit=round(digit, 2)) + rows + "}\n", encoding="utf-8")
    print(f"{len(widths)} characters, digits at {digit:.2f} pt -> {path}")


if __name__ == "__main__":
    main()
