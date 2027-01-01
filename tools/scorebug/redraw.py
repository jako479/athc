"""Draws the pictures in docs/images/scorebug that show our colors, from the project's own
files.

    uv run python tools/scorebug/redraw.py           every picture
    uv run python tools/scorebug/redraw.py <tool>    one tool's, by its file's name without .py

Each tool runs as its own process, with the arguments it was run with on 2026-12-29, and
draws PNGs into a temporary folder. to_jpg.py then saves them the way the committed
pictures were saved, so a picture that shows the same comes out as the same file, and git
lists only the ones that really changed. team_colors.py is first, and writes the sheet
into docs/images/scorebug itself, as network_colors.py does.

nfl_score_styles.py and uniforms_1998.py are not started here: their pictures have only
real pictures in them, and none of our colors.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "scorebug"
IN = TOOLS / "inputs"
IMAGES = ROOT / "docs" / "images" / "scorebug"
# Their documents go into the season's folder, as to_jpg.py expects them there.
NETWORKS = ("cbs", "espn", "fox", "nbc", "netflix", "prime", "world")
SEASON = "2026"
# These have a folder of their own, which to_jpg.py knows as well.
MODERN = "modern-logos"


def runs(work: Path) -> dict[str, list[list[str | Path]]]:
    """Each drawing tool, and the arguments of each of its runs."""
    documents: list[str | Path] = [
        IN / "nets",
        IN / "overtime" / "real",
        IN / "nodown" / "real",
        work,
    ]
    return {
        # It takes no argument, and writes docs/images/scorebug/team-colors.png itself.
        "team_colors": [[]],
        # It writes docs/images/scorebug/network-colors.png itself.
        "network_colors": [[*documents[:3], IMAGES]],
        "score_teams": [
            [network, work / f"score-teams-{network}.png", IN / "field.png"]
            for network in NETWORKS
        ],
        "network_documents": [
            documents,
            [*documents, "versus", IN / "nodown" / "versus-top.png"],
        ],
        "modern_logos": [documents],
        "score_possession": [[work]],
        "score_play_clock": [[work]],
        # Its first argument is where plaintext.py is.
        "score_styles": [[TOOLS, work]],
    }


def start(tool: str, arguments: list[str | Path]) -> None:
    command = [sys.executable, TOOLS / f"{tool}.py", *arguments]
    subprocess.run([str(part) for part in command], cwd=ROOT, check=True)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="redraw-") as folder:
        work = Path(folder)
        every = runs(work)
        wanted = sys.argv[1:] or list(every)
        unknown = [tool for tool in wanted if tool not in every]
        if unknown:
            sys.exit(
                f"No such tool: {', '.join(unknown)}. There are: {', '.join(every)}"
            )
        for tool in wanted:
            for arguments in every[tool]:
                start(tool, arguments)
        start("to_jpg", [work, work / "jpg", IMAGES, work / "diff"])
        for picture in sorted((work / "jpg").iterdir()):
            target = IMAGES / SEASON if picture.stem in NETWORKS else IMAGES
            if picture.stem.startswith(MODERN):
                target = IMAGES / MODERN
            target.mkdir(exist_ok=True)
            shutil.copyfile(picture, target / picture.name)
            print("wrote", (target / picture.name).relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
