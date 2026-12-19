# athc release

Dev-facing process for cutting an athc release. End-user install behavior lives in [installer.md](installer.md).

## Versioning

- **Scheme**: SemVer (`MAJOR.MINOR.PATCH`): a fix bumps PATCH, a new feature MINOR, and a change that breaks a command, option or settings file MAJOR.
- **Source of truth**: `version = "..."` in `pyproject.toml`. Code reads it via `importlib.metadata.version(...)`; never hard-code.
- **Install order**: the setup.exe refuses to install over a newer installed version, compared as dotted numbers.

## Release steps

1. Bump `version` in `pyproject.toml`, then run `uv lock`: `uv.lock` records athc's own version, and the build stops when it is out of date.
2. Add the version's entry at the top of `docs/usage/CHANGELOG.txt`, with the release date: only the major changes a coach would notice, one line each, under Added, Changed, Removed and Fixed (Keep a Changelog's order; an empty group is left out). The lines under `UNRELEASED` are folded into it, and that heading goes. It is the only changelog, and it ships.
3. Check that `docs/usage/` still matches the commands' behavior and help.
4. Update `STATUS.md` and `WORKLOG.md` for the release.
5. Run the four checks: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .` and `uv run pyright`.
6. Run `packaging/release-build.ps1` to produce `dist/athc-<ver>-setup.exe`.
7. Run `packaging/release-test.ps1` to test it in Windows Sandbox.
8. Commit the files the setup.exe was built from, then tag: `git tag v<ver>`. Tag only after the test passes, so a tag never names a build that failed.
9. Push the commit and the tag: `git push`, then `git push origin v<ver>`.
10. Distribute the setup.exe.
