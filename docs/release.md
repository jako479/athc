# athc release

Dev-facing process for cutting an athc release. End-user install behavior lives in [installer.md](installer.md).

## Versioning

- **Scheme**: SemVer (`MAJOR.MINOR.PATCH`). Stay below `1.0.0` until interfaces are committed-to.
- **Source of truth**: `version = "..."` in `pyproject.toml`. Code reads it via `importlib.metadata.version(...)`; never hard-code.
- **Install order**: the setup.exe refuses to install over a newer installed version, compared as dotted numbers.

## Release steps

1. Bump `version` in `pyproject.toml`, then run `uv lock`: `uv.lock` records athc's own version, and the build stops when it is out of date.
2. Add the version's entry at the top of `docs/usage/CHANGELOG.txt`, with the release date: what a coach would notice, one line each. It is the only changelog, and it ships. 0.1.0 shipped none, so 0.2.0 creates the file, plain text like the other usage docs, with a "First release" entry for 0.1.0 below its own, and adds `CHANGELOG.txt` to the file list in `docs/usage/README.txt` and to the installed-docs list in `packaging/sandbox-steps.ps1`.
3. Check that `docs/usage/` still matches the commands' behavior and help.
4. Update `STATUS.md` and `WORKLOG.md` for the release.
5. Run the four checks: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .` and `uv run pyright`.
6. Run `packaging/release-build.ps1` to produce `dist/athc-<ver>-setup.exe`.
7. Run `packaging/release-test.ps1` to test it in Windows Sandbox.
8. Commit the files the setup.exe was built from, then tag: `git tag v0.X.0`. Tag only after the test passes, so a tag never names a build that failed.
9. Push the commit and the tag: `git push`, then `git push origin v0.X.0`.
10. Distribute the setup.exe.
