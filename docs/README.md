# Docs

A map of `docs/`: `release.md` and `installer.md`, then one folder per kind of doc, flat inside, the file name the subject. What each kind of doc contains: [design/architecture.md](design/architecture.md#docs).

- [release.md](release.md) — versioning and the release flow
- [installer.md](installer.md) — the setup.exe: build, config deploy and upgrade rules
- `usage/` — the end-user docs the installer ships, plain text: [README.txt](usage/README.txt) (install, first-time setup, getting started, the status words, exit codes, settings, troubleshooting, getting help), one file per command and, from 0.2.0, `CHANGELOG.txt`, what changed in each version
- `design/` — how athc is built: [architecture.md](design/architecture.md) and the conventions every command and library follows, the two test tiers ([testing-unit.md](design/testing-unit.md), [testing-integration.md](design/testing-integration.md)), the reference projects, then one doc per tool or library, named after its package; `design/TODO/` holds the pending designs and plans
- `superpowers/` — specs and plans of built work; what lasts is in `design/`
- `specs/` — the third-party rules athc follows, each restated in full from its source; how athc applies one is in its library's design doc
- `formats/` — every game file's format, each beside its ImHex and Hex Workshop patterns; its README says what each game file holds
- `research/` — research notes, and what was learned about the game and the league
- `images/` — the pictures the docs show, a folder per tool; the scorebug's are listed in [images/scorebug](images/scorebug/README.md), and drawn by the helper programs in [tools/scorebug](../tools/scorebug/README.md)
