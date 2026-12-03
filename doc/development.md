# Development

Working on the code: the commands, the layout, the golden corpus, CI and releases. Commit and versioning conventions are in [AGENTS.md](../AGENTS.md).

## Commands

```bash
uv sync                          # Python 3.15 and the dev tools
uv run pytest                    # all tests in parallel (pytest-xdist), with the coverage gate (98%)
uv run ruff check . && uv run ruff format .
uv run pre-commit run --all-files  # ruff, mypy, bandit, hadolint, workflow and Renovate schemas, file checks
```

## Layout

```
├── src/sunrise_sunset_calendar/
│   ├── app.py          # WSGI app: configuration, routing, headers, input sanitisation; main() serves it
│   ├── api.py          # the JSON endpoint: the sun and the moon at a moment, the date's hours
│   ├── feed.py         # generate_calendar(): builds the VCALENDAR, one function per kind of event
│   ├── describe.py     # the text of each event: sections, schedules, explanations
│   ├── formatting.py   # how lengths, times, percentages and changes are written
│   ├── ical.py         # iCalendar escaping and folding, VEVENTs
│   ├── year.py         # a place's year: extremes, polar periods, days of change, weeks
│   ├── periods.py      # a solar day's periods: daylight, twilights, night and its dark sky
│   ├── astronomy.py    # skyfield: sun_events(), twilight, equinoxes and solstices, moon phases, moonrise and moonset
│   ├── clock.py        # dates and times in the feed's zone, on datetime and zoneinfo
│   ├── numbers.py      # rounding, and how coordinates are written
│   ├── place.py        # where the sky is seen from
│   ├── web.py          # the web page, from templates/page.html
│   ├── strings.py      # all user-facing text
│   ├── timezones.py    # accepted time zones (the tz database's zone.tab, plus UTC)
│   ├── cache.py        # per-request memoisation
│   ├── assets/         # the page's CSS and JavaScript
│   └── data/           # the JPL DE442 excerpt (see astronomy.py)
├── doc/                # events in detail, and this page
└── tests/              # unit, integration, reference and accuracy suites, the golden corpus
```

## Golden corpus

`tests/golden/` holds 431 recorded responses:
- 46 locations: polar day and night, both hemispheres, the equator, the date line, and every kind of DST rule, including changes at midnight;
- the full default window, and extra dates (DST changes, New Year, a leap day);
- every combination of event types for six representative places;
- notes, heights above the horizon, alerts, malformed input and environment settings;
- the moon's events, eclipses included, in four places, and golden and blue hour events;
- the web page and its form, and the JSON endpoint.

`test_golden.py` replays every request and compares the bytes, apart from `DTSTAMP`, the moment a feed is generated. When the output changes on purpose, `uv run python -m tests.golden.make_corpus` records the corpus again; review the changed lines before committing.

`test_width.py` measures every data line of every recorded description as macOS Calendar draws it, from the character widths in `widths.py` (every digit at the widest), and holds it to the 274.4 points that fitted the event popover. When a description gains a character the table lacks, `uv run python -m tests.golden.measure_widths` measures them all again; it needs macOS, as it asks CoreText. Prose (a sentence ending in a full stop, or a line over 60 characters) may wrap.

## Performance

The server is waitress, one process: about 30 MiB idle, and at most about 70 MiB with the default two threads (80 MiB with four) while new places are searched. A place's first feed takes about a second (up to two above 60° of latitude) while skyfield searches its years, one search at a time. Each search covers a UTC year for a place and stays cached across requests, about 50 kB a year and place; a full feed takes about 15 MB while it is built. `astronomy.py` says how to make the ephemeris excerpt again.

## CI and deploys

CI runs ruff and the tests through `mbologna/.github`'s `python-ci`, then builds the image and smoke-tests it: the image must answer the health check and serve a feed. Each push to `main` that changes the image publishes it as `latest` and `sha-<commit>` and deploys it to Cloud Run by its digest. Images carry no version.

The skeleton (Dockerfile, CI, lint and test settings) comes from [python-app-template](https://github.com/mbologna/python-app-template); `.copier-answers.yml` records the answers its updates read.

## Releases

Releases are a changelog: [auto-release](https://github.com/mbologna/auto-release) tags `vX.Y.Z` every Monday from the Conventional Commit types merged since the last tag, with a GitHub Release listing them. A tag builds nothing and deploys nothing; `main` is what runs. The rules are in [AGENTS.md](../AGENTS.md#versioning).

To see the next release before Monday, open the "Release preview" job summary in a pull request's checks or in the latest CI run on `main`, or run in a clone:

```bash
docker run --rm -v "$PWD:/repo:ro" -w /repo -e AUTO_RELEASE_STRATEGY=conventional -e AUTO_RELEASE_FORGE=none \
  ghcr.io/mbologna/auto-release:2.0.2 auto-release plan
```

The preview shows a maintenance release only once it is due, when the last tag is a week old.
