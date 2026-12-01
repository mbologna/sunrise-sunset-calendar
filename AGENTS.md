# AGENTS.md: sunrise-sunset-calendar

iCalendar feed of sunrise, sunset, twilight and moon phases for any location, computed from the JPL DE442 ephemeris with skyfield. User-facing docs: `README.md`; the events in detail: `doc/events.md`; working on the code: `doc/development.md`.

## Layout

- `src/sunrise_sunset_calendar/`: the package. `app.main()` is the console
  script `sunrise-sunset-calendar`, the image's entry point: a web service
  that serves the page, the feed and the JSON endpoint (`api.py`) with
  waitress on `$PORT` (8080).
- `tests/`: pytest. `tests/golden/` replays a corpus of recorded responses
  and compares the bytes; `make_corpus.py` records it again when the output
  changes on purpose (`doc/development.md`, "Golden corpus").
- `Dockerfile`: two stages, `uv sync --locked` into `/opt/venv`
  (dependencies first, then the app), then a runtime without pip.
- CI builds the image, pushes it to ghcr.io on every main build, and
  deploys it to Cloud Run by digest; the `auto-release` job tags the weekly
  changelog release.

## Conventions

- Conventional Commits, header at most 72 characters. The commit subjects
  that reach main are the changelog: `feat`/`fix`/`perf` release, `refactor`,
  `test`, `docs`, `ci`, `chore` don't (a dependency update to runtime files
  goes into the weekly maintenance release). CI lints every commit with
  [commitlint-config-mbologna](https://github.com/mbologna/commitlint-config)
  and rejects `fixup!` commits; pull requests merge with a merge commit.
- Every push to main that changes the image publishes it as `latest` and
  `sha-<commit>` and deploys it, by digest, to the Cloud Run service. Images
  carry no version.
- Coverage may not drop below `fail_under` in `pyproject.toml`; raise it
  when tests are added, through the template answer so the two stay equal:
  `uvx copier update --defaults --vcs-ref=:current: -d coverage_fail_under=N`.
- Dependencies: `uv add <pkg>`; uv.lock is committed and the image installs
  it with `--locked`. `exclude-newer` keeps releases younger than 7 days out.
- The pre-commit hooks run ruff, mypy and bandit in the project's
  environment (`uv run`): type stubs (`types-requests` and the like) go in
  the `dev` group, `uv add --dev <stubs>`.
- The image: non-root (uid 1000, `appuser`), no pip, nothing written outside
  `/tmp` or a mounted volume; the app itself writes nothing to disk.
- One program in the image is its `ENTRYPOINT`, and flags go in the
  container's arguments. With several programs the image has a default
  `CMD`, or none, and a deployment's command picks one.

## Releases

- auto-release tags every Monday at 06:00 UTC, and cuts a maintenance
  release when only dependency updates landed. A push to main that fixes a
  CVE (a `fix(security)` commit, or a Dockerfile base image update that
  drops fixable HIGH or CRITICAL findings) is tagged at once.
- A tag deploys nothing: `main` is what runs on Cloud Run.
- The "Release preview" job summary on each pull request and push to main
  shows the version and notes the next Monday run would tag.

## Versioning

Plain SemVer, per the
[versioning standard](https://github.com/mbologna/.github/blob/main/VERSIONING.md):
`vX.Y.Z` tags with a GitHub Release each, a changelog of what main already
deployed. A tag builds no image.

- Never create, move or delete tags, and never edit a version number to cut
  a release: auto-release tags from the commit types (`feat` minor; `fix`,
  `perf`, `revert` patch; `!` or a `BREAKING CHANGE:` footer major).
- Write Conventional Commit subjects; they decide the next version.
- `version` in `pyproject.toml` is a placeholder and stays `0.0.0`.

## Template

The skeleton comes from https://github.com/mbologna/python-app-template
(`.copier-answers.yml`). Renovate's copier manager opens a pull request
for each template release; resolve conflicts in favour of this project's
code. By hand: `uvx copier update`, then `uv lock` if dependencies changed.
To change an answer: `uvx copier update -d <question>=<value>`.

`README.md` and this file are the project's after the first copy, but keep
the template's skeleton: README's badges, then Development, Why not an
existing tool, Versioning and Licence; here Layout, Conventions, then the
project's own sections, Versioning and Template. The Versioning, Licence
and Template text matches what the template renders for these answers.
The template's `scripts/check-project-docs.py` compares them.
