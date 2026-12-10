# athc release

Dev-facing process for cutting an athc release. End-user install behavior lives in [installer.md](installer.md).

## Versioning

- **Scheme**: SemVer (`MAJOR.MINOR.PATCH`). Stay below `1.0.0` until interfaces are committed-to.
- **Source of truth**: `version = "..."` in `pyproject.toml`. Code reads it via `importlib.metadata.version(...)`; never hard-code.
- **Install order**: the setup.exe refuses to install over a newer installed version, compared as dotted numbers.

## Release steps

1. Bump `version` in `pyproject.toml`.
2. Add the version's entry at the top of `docs/usage/CHANGELOG.txt`, with the release date: what a coach would notice, one line each. `CHANGELOG.md` is the repo's own record and does not ship.
3. Check that `docs/usage/` still matches the commands' behavior and help.
4. Commit, then tag: `git tag v0.X.0`.
5. Run `packaging/release-build.ps1` to produce `dist/athc-<ver>-setup.exe`.
6. Run `packaging/release-test.ps1` to test it in Windows Sandbox.
7. Distribute the setup.exe.
