# sunrise-sunset-calendar

[![CI](https://github.com/mbologna/sunrise-sunset-calendar/actions/workflows/ci.yml/badge.svg)](https://github.com/mbologna/sunrise-sunset-calendar/actions/workflows/ci.yml)
[![coverage gate](https://img.shields.io/badge/coverage%20gate-%E2%89%A598%25-brightgreen)](pyproject.toml)
[![release](https://img.shields.io/github/v/release/mbologna/sunrise-sunset-calendar?sort=semver)](https://github.com/mbologna/sunrise-sunset-calendar/releases)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.15-blue?logo=python&logoColor=white)](pyproject.toml)
[![image](https://img.shields.io/badge/image-ghcr.io%2Fmbologna%2Fsunrise--sunset--calendar-blue?logo=docker&logoColor=white)](https://github.com/mbologna/sunrise-sunset-calendar/pkgs/container/sunrise-sunset-calendar)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/)
[![security: bandit](https://img.shields.io/badge/security-bandit-yellow.svg)](https://github.com/PyCQA/bandit)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![Renovate](https://img.shields.io/badge/renovate-enabled-brightgreen?logo=renovatebot)](https://docs.renovatebot.com/)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-%23FE5196?logo=conventionalcommits&logoColor=white)](https://www.conventionalcommits.org/)
[![Copier](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/copier-org/copier/master/img/badge/badge-grayscale-inverted-border-orange.json)](https://github.com/mbologna/python-app-template)

An [iCalendar](https://en.wikipedia.org/wiki/ICalendar) feed of daylight, night, twilight, golden and blue hour and the moon for any coordinates, computed from NASA JPL's [DE442 ephemeris](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de442_tech-comments.txt) with [skyfield](https://rhodesmill.org/skyfield/). Google Calendar, Apple Calendar and Outlook subscribe to it; a web page builds the URL. Unlike printable sun tables or city-only apps, it is a feed for any place, polar days and nights included.

## What you get

A Night event, as an iPhone or Google Calendar shows it:

```
🌘 15h 04m night (63%)

📊 24 hours, midnight to midnight
🟦🟦🟦🟦🟨🟨🟨🟨🟦🟦🟦🟦
🟨 Daylight: 8h 57m (37%)
🟦 Night: 15h 03m (63%)

🌙 Night 16:39–07:43
1m 35s longer than last night (+0.2%)
Year: 8h 17m –––––––––● 15h 20m
Shortest Jun 20: +6h 46m (+82%)
Longest Dec 21: −16m (−1.7%)
Longer than 325 of 365 nights (89%)

🌘 Moon
Waning Crescent, 43% lit
Moonless from 18:25 to rise 00:44
While up, it washes out the faintest stars.

🕒 Tonight
16:39–17:12 🌇 Civil
  No lamps needed until last light
…
18:25–05:56 ✨ Dark sky
  The sky at its darkest
…

ℹ️ About
Sunset to sunrise, while the sun is below the horizon. …
```

- **Daylight and night**: sunrise to sunset and sunset to sunrise, titled with their length and share of the day, with the 24-hour bar, when they run, the change since yesterday and the year's extremes. Daylight adds what the sun does and blue and golden hour; night adds the moon and what happens in it.
- **Twilights**: morning and evening civil, nautical and astronomical twilight, each as its own event, with the dawn or dusk around it in time order: where its light is, what ends it, and the sunrise or sunset.
- **Golden and blue hour**, if you ask for them: morning and evening, laid out like the twilights, each with the compass point the sun rises or sets at, the moon and the sun's path.
- **Weekly summaries**, Sunday to Saturday, with daylight and night.
- **The moon**, if you ask for it: each principal phase with the date's moonrise and moonset, supermoons, micromoons and blue moons, and the lunar eclipses the place can see.
- **Equinoxes and solstices**, named by the local season.
- **Days of change**: sunrises or sunsets turning earlier or later, 12 hours of daylight, meteorological seasons, and the start and end of midnight sun, polar night and fully dark nights.
- **Correct times** across daylight-saving changes and through polar day, polar night and white nights.

Pick any event types: periods you leave out are still listed in the events you keep. [doc/events.md](doc/events.md) has the details: every event, the layout, which event carries what, and the polar cases.

## Subscribe

Open the web page (`/?token=…`), pick a place and event types, and tap **Subscribe in Apple Calendar** (iPhone, iPad, Mac) or **Add to Google Calendar**; any other app takes the URL the page shows. Calendar apps refresh subscriptions on their own schedule, Google every few hours to a day. Or build the URL yourself:

`https://example.com/?feed=1&token=TOKEN&lat=40.7128&lon=-74.0060&zone=America/New_York&daynight=1`

| Parameter | Required | Values |
|-----------|----------|--------|
| `feed` | yes | `1` |
| `token` | yes | `AUTH_TOKEN`, or one of `AUTH_TOKENS` |
| `lat`, `lon` | yes | -90 to 90, -180 to 180 |
| `zone` | yes | IANA time zone, e.g. `Europe/Rome` |
| `location` | no | Name shown in the calendar title |
| `elev` | no | Metres (0 to 9000) above the horizon you see, as from a tenth floor or a sea cliff: sunrise and moonrise come earlier, sunset and moonset later. Not the altitude of a plain, whose horizon is level |
| `civil`, `nautical`, `astro` | no | `1` adds that twilight's morning and evening events |
| `daynight` | no | `1` adds daylight, night and weekly summary events |
| `moon` | no | `1` adds the moon's principal phases and the lunar eclipses visible from the place, as all-day events |
| `photo` | no | `1` adds golden hour (sun 4° below to 6° above) and blue hour (6° to 4° below) events, morning and evening |
| `desc` | no | Note appended to daylight and night events |
| `alert` | no | Minutes (0 to 180) before sunrise and sunset for an alert |
| `dayalert` | no | Minutes from an all-day event's midnight (-1440 to 1440) for an alert: `540` is 9:00 that day, `-900` 9:00 the day before |

Subscribed events can't be edited, so a different alert has to come from the feed: see [Alerts](doc/events.md#alerts).

## Run it

With [uv](https://docs.astral.sh/uv/), from a clone, or with the image CI publishes on every push to `main`:

```bash
uv sync
AUTH_TOKEN="$(openssl rand -hex 32)" PORT=8000 uv run sunrise-sunset-calendar

docker run -p 8080:8080 -e AUTH_TOKEN="$(openssl rand -hex 32)" ghcr.io/mbologna/sunrise-sunset-calendar:latest
```

Then open `http://localhost:8000/?token=<the token>`; without the token the page answers 403, like the feed. The server is [waitress](https://docs.pylonsproject.org/projects/waitress/) in one process, small enough for a 128 MiB [Cloud Run](https://cloud.google.com/run) instance. A place's first feed takes about a second while skyfield searches its years; later feeds reuse them. The image runs as an unprivileged user and has no pip.

## Configuration

All settings are environment variables.

| Setting | Default | Meaning |
|---------|---------|---------|
| `AUTH_TOKEN` | none (required) | Secret in the feed URLs and the page's. Without it, or `AUTH_TOKENS`, every request gets a 500. |
| `AUTH_TOKENS` | none | More secrets, comma-separated. Give each person their own: removing one revokes that person's feeds only. |
| `CALENDAR_WINDOW_DAYS` | `400` | Days of future events; the ephemeris ends in 2150, so no feed reaches past 2148 |
| `CALENDAR_PAST_DAYS` | `30` | Days of past events |
| `UPDATE_INTERVAL` | `86400` | Refresh interval suggested to calendar apps, in seconds |
| `PORT` | `8080` | Port the server listens on |
| `THREADS` | `2` | Requests served at once; a full feed takes about 15 MB while it is built |

## Endpoints

| Path | Response |
|------|----------|
| `/?token=…` | The web page that builds subscription URLs |
| `/?feed=1&…` | The feed |
| `/api/v2/now?lat=…&lon=…&zone=…` | The sun, the moon and the local date, as JSON |
| `/assets/` | The page's CSS and JavaScript; its address search calls [Nominatim](https://nominatim.org/) |
| `/health` | `{"status":"ok","years":[2000,2148]}`; 503 when the feed window reaches outside those years |

Every other path returns 404. Responses carry strict security headers, and a `Content-Security-Policy` that allows only the page's own files and Nominatim. Feeds are `Cache-Control: private` with a weak `ETag`: a matching `If-None-Match` gets a 304 without the feed being built, until local midnight or the next deploy. Text of 1 KB or more is gzipped for clients that accept it; a year of events shrinks about 27 times. Behind a proxy, subscription URLs use the `X-Forwarded-Host` header.

## JSON API

`GET /api/v2/now?token=TOKEN&lat=41.9028&lon=12.4964&zone=Europe/Rome` answers with the sun and the moon now, or at `at` (a Unix time, or an ISO 8601 date and time read in `zone`), between 2000 and 2148, seen from `elev` metres above the horizon (0 if left out), with the local date's events, hours, daylight and night.

```json
{
  "at": "2026-11-20T12:42:00+01:00",
  "location": {"lat": 41.9028, "lon": 12.4964, "elev": 0, "zone": "Europe/Rome"},
  "sun": {
    "altitude": 27.42, "azimuth": 192.3, "up": true, "period": "daylight",
    "next": {"event": "sunset", "at": "2026-11-20T16:45:19+01:00"}
  },
  "day": {
    "date": "2026-11-20", "polar": null,
    "events": {
      "astronomical_dawn": "2026-11-20T05:28:00+01:00", "nautical_dawn": "2026-11-20T06:01:10+01:00",
      "civil_dawn": "2026-11-20T06:35:12+01:00", "sunrise": "2026-11-20T07:05:32+01:00",
      "solar_noon": "2026-11-20T11:55:37+01:00", "sunset": "2026-11-20T16:45:19+01:00",
      "civil_dusk": "2026-11-20T17:15:39+01:00", "nautical_dusk": "2026-11-20T17:49:41+01:00",
      "astronomical_dusk": "2026-11-20T18:22:49+01:00"
    },
    "hours": {
      "daylight": {"seconds": 34787, "percent": 40.26},
      "night": {"seconds": 51613, "percent": 59.74}
    },
    "timeline": [
      {"period": "dark", "start": "2026-11-20T00:00:00+01:00", "end": "2026-11-20T05:28:00+01:00"},
      {"period": "astronomical_twilight", "start": "2026-11-20T05:28:00+01:00", "end": "2026-11-20T06:01:10+01:00"},
      "…"
    ],
    "daylight": {
      "seconds": 34787,
      "vs_yesterday": {"seconds": -115, "percent": -0.33},
      "year": {
        "shortest": {"date": "2026-12-21", "day_length": 32854},
        "longest": {"date": "2026-06-21", "day_length": 54834},
        "shorter_days": 62, "days": 365
      }
    },
    "night": {
      "start": "2026-11-20T16:45:19+01:00", "end": "2026-11-21T07:06:43+01:00", "seconds": 51684,
      "vs_last_night": {"seconds": 115, "percent": 0.22},
      "dark": {"start": "2026-11-20T18:22:49+01:00", "end": "2026-11-21T05:29:01+01:00", "seconds": 39972}
    }
  },
  "moon": {
    "altitude": -15.77, "azimuth": 70.22, "up": false, "illumination": 78.8, "phase": "Waxing Gibbous",
    "next_phase": {"name": "Full Moon", "at": "2026-11-24T15:53:34+01:00"},
    "next_rise": "2026-11-20T14:05:57+01:00", "next_set": "2026-11-21T03:13:29+01:00"
  }
}
```

| Field | Meaning |
|-------|---------|
| `altitude`, `azimuth` | Degrees: the body's centre above the horizon, without refraction, and from north |
| `up` | The sun's centre above −0.8333° (lower with `elev`); the moon's upper limb above the horizon |
| `sun.period` | `daylight`, `civil_twilight`, `nautical_twilight`, `astronomical_twilight` or `dark` (sun more than 18° down) |
| `sun.next` | The next sun event and its time |
| `day.events` | The local date's sun events; `null` when one doesn't happen. `polar` is `"day"`, `"night"` or `null` |
| `day.hours` | Daylight and night (the sun down) on the date, in seconds and as a percentage of its 23, 24 or 25 hours: the feed's 📊 block |
| `day.timeline` | The date, midnight to midnight, as the periods the sun goes through, named as in `sun.period` |
| `day.daylight` | Sunrise to sunset: length, change since yesterday, and the year's shortest and longest day with today's rank |
| `day.night` | Tonight, sunset to the next sunrise, with the change since last night; `dark` is its astronomical night. `null` under the midnight sun; `dark` is `null` in white nights |
| `moon` | Position, phase and illumination, the next principal phase, the next rise and set |

Percentages keep two decimals. The token can come in an `Authorization: Bearer TOKEN` header instead of `?token=`, which keeps it out of logs; the header wins. Without a valid token: 401 with `WWW-Authenticate: Bearer`. Input it can't read: 400 with `{"error": "…"}`. Responses are `no-store`.

## Accuracy

- The sun and the moon come from JPL's DE442 (2024) through skyfield, with ΔT and leap seconds from its IERS tables. The package ships a 12 MB excerpt for 1999–2150; nothing is downloaded at run time.
- Sunrise and sunset are the sun's centre 0.8333° below the horizon (refraction plus its radius, the US Naval Observatory's definition). Twilight, blue hour and golden hour use −18°, −12°, −6°, −4° and +6°.
- With `elev`, sunrise, sunset, moonrise and moonset use a horizon lowered by its dip, 1.76′ times the square root of the height in metres (refraction included): from 100 m, about 0.29°, or two minutes of sunrise at mid-latitudes. The twilight angles stay as defined.
- skyfield's search misses crossings that skim the horizon, so from 60° of latitude for the moon and 85° for the sun the altitude is sampled every 10 minutes and each crossing refined; where both methods work they agree to a millisecond.
- Tests check sunrise against Paul Schlyter's sunriset algorithm within 2 minutes, every day for a year in three cities; twilight against published Mapello times within a minute; equinoxes, solstices and moon phases within 60 seconds, illumination within 1%; and moonrise and moonset against the US Naval Observatory within 30 seconds. Real times can differ by a minute or more near the horizon: refraction changes with the weather, and the feed assumes a flat horizon at sea level.

Time zones come from the pinned [`tzdata`](https://pypi.org/project/tzdata/) package, never the host.

## More

- [doc/events.md](doc/events.md): the events in detail.
- [doc/development.md](doc/development.md): working on the code, the golden corpus, CI and releases.
- `main` is what runs: each push that changes the image deploys it. Releases are a weekly changelog of [GitHub Releases](https://github.com/mbologna/sunrise-sunset-calendar/releases).
- skyfield is MIT, like the code, and the DE442 ephemeris is a work of NASA JPL.

## Development

```sh
uv run pytest                     # in parallel (-n auto), with the coverage gate from pyproject.toml
uv run ruff check . && uv run ruff format --check .
uv run pre-commit install         # the same checks before each commit
docker build -t sunrise-sunset-calendar .
```

`tests/golden/` holds recorded feeds, pages and JSON responses, and the tests
compare every byte; `uv run python -m tests.golden.make_corpus` records them
again when the output changes on purpose.
[doc/development.md](doc/development.md) has the details.

Dependencies resolve only to releases at least 7 days old (`exclude-newer`
in `pyproject.toml`), and the image installs exactly what `uv.lock` pins.
To take a CVE fix released less than 7 days ago, add the package to
`exclude-newer-package` as `<name> = false`, run `uv lock`, and remove the
entry once the release is a week old.

The skeleton (Dockerfile, CI, lint and test configuration) comes from
[python-app-template](https://github.com/mbologna/python-app-template);
Renovate proposes its updates as pull requests.

## Why not an existing tool

Printable sun tables and city-only apps cover part of this. This is a
calendar feed for any coordinates, polar days and nights included, that
Google Calendar, Apple Calendar and Outlook subscribe to.

## Versioning

Every push to main that changes the image publishes it as `latest` and
`sha-<commit>` and deploys it, by digest, to the Cloud Run service.
The `sha-*` images are the rollback window.

Releases are the git tags `vX.Y.Z` and their GitHub Releases, a changelog
of what main already deployed. They follow SemVer:
[auto-release](https://github.com/mbologna/auto-release) tags them from the
Conventional Commit types (`feat` minor; `fix`, `perf`, `revert` patch; a
breaking change major). A weekly CI run (Monday 06:00 UTC) tags the next
version when such a commit landed, or a maintenance patch when dependency
updates are waiting; a CVE fix releases on the push that brings it. A tag
builds no image. `version` in `pyproject.toml` is a placeholder and stays
`0.0.0`. See the
[versioning standard](https://github.com/mbologna/.github/blob/main/VERSIONING.md).

## Licence

MIT: see [LICENSE](LICENSE).
