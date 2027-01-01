"""Draws the pictures in docs/images/scorebug that show our colors, from the project's own
files.

    uv run python tools/scorebug/redraw.py           every picture
    uv run python tools/scorebug/redraw.py <tool>    one tool's, by its file's name without .py

Each tool runs as its own process, several at once, and draws PNGs into a temporary folder.
to_jpg.py then saves them where they belong, each time the same way: so a picture that shows
the same comes out as the same file, and git lists only the ones that really changed.

nfl_score_styles.py and uniforms_1998.py are not started here: their pictures have only
real pictures in them, and none of our colors.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from to_jpg import NETWORKS

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "scorebug"
IN = TOOLS / "inputs"
IMAGES = ROOT / "docs" / "images" / "scorebug"


def runs(work: Path) -> dict[str, list[list[str | Path]]]:
    """Each drawing tool, and the arguments of each of its runs."""
    documents: list[str | Path] = [
        IN / "nets",
        IN / "overtime" / "real",
        IN / "nodown" / "real",
        work,
    ]
    return {
        "team_colors": [[work]],
        "network_colors": [documents],
        "score_teams": [
            [network, work / f"every-team-{network}.png", IN / "field.png"]
            for network in NETWORKS
        ],
        "network_documents": [
            documents,
            [*documents, "versus", IN / "nodown" / "versus-top.png"],
        ],
        "modern_logos": [documents],
        "flags": [[work]],
        # Its first argument is where plaintext.py is.
        "score_styles": [[TOOLS, work]],
    }


def start(tool: str, arguments: list[str | Path]) -> str:
    """Run a tool, and return what it printed."""
    command = [sys.executable, TOOLS / f"{tool}.py", *arguments]
    done = subprocess.run(
        [str(part) for part in command], cwd=ROOT, capture_output=True, text=True
    )
    if done.returncode:
        raise RuntimeError(f"{tool}.py failed:\n{done.stdout}{done.stderr}")
    return done.stdout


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
        jobs = [(tool, arguments) for tool in wanted for arguments in every[tool]]
        with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
            for (tool, _), said in zip(jobs, pool.map(lambda job: start(*job), jobs)):
                print(f"--- {tool}\n{said}", end="")
        ready = work / "ready"
        print("--- to_jpg\n" + start("to_jpg", [work, ready, IMAGES, work / "diff"]))
        for picture in sorted(path for path in ready.rglob("*") if path.is_file()):
            target = IMAGES / picture.relative_to(ready)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(picture, target)


if __name__ == "__main__":
    main()
