"""`athc profile diff` — show differences between two .prf profiles.

Default report goes to the console. `--output FILE` writes it instead, format
from the extension: `.txt` (the console text) or `.csv` (one row per change).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import click

from athc.cli import CONTEXT_SETTINGS, league_option, team_option
from athc.cli.profile import profile
from athc.cli.profile._common import TEAM_HELP, epilog, one_profile, team_profiles
from athc.console import console
from athc.fbpro98_profile import ProfileType, read_profile
from athc.plural import count_noun
from athc.profile import ProfileDiff, SituationChange, SlotChange, diff_profiles
from athc.profile.display import category_label

_OUTPUT_FORMATS = ("csv", "txt")


def _output_format(
    ctx: click.Context, param: click.Parameter, value: Path | None
) -> Path | None:
    """`--output` as given, when its extension names a format. Raised here, in
    the option's own callback, Click names the option in the error."""
    if value is not None and _infer_format(value) is None:
        raise click.BadParameter("must have a .txt or .csv extension.")
    return value


@profile.command(
    name="diff",
    context_settings=CONTEXT_SETTINGS,
    epilog=epilog(
        "athc profile diff off1 off2",
        "athc profile diff off1 try.prf -o changes.csv",
    ),
)
@click.argument("profile1", help="A .prf file or a profile keyword.")
@click.argument("profile2", help="The profile to compare it with, named the same way.")
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    default=None,
    metavar="FILE",
    callback=_output_format,
    help="Write the report to FILE instead of stdout (.txt, or .csv for Excel).",
)
@team_option(TEAM_HELP)
@league_option
@click.pass_context
def diff(
    ctx: click.Context,
    profile1: str,
    profile2: str,
    output: Path | None,
    team: str | None,
    league: str | None,
) -> None:
    """Show differences between two profiles.

    Shows only what changed; both profiles must be the same side.
    """
    profiles = team_profiles((profile1, profile2), team=team, league=league)
    first_path = one_profile(profile1, profiles)
    first_profile = read_profile(first_path)
    second_path = one_profile(profile2, profiles)
    result = diff_profiles(
        first_profile,
        read_profile(second_path),
        a_path=first_path,
        b_path=second_path,
    )
    first, second = str(first_path), str(second_path)
    if output is None:
        console.print(render(result, first, second))
    else:
        content = (
            render_csv(result, first, second)
            if _infer_format(output) == "csv"
            else render(result, first, second) + "\n"
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content.encode("utf-8"))
        console.ok(f"{output}: written")
    ctx.exit(0 if result.is_empty else 1)


def render(result: ProfileDiff, a_name: str, b_name: str) -> str:
    """Render a `ProfileDiff` as the text report."""
    if result.is_empty:
        return f"{a_name} and {b_name} are identical."
    lines = [f"{a_name} -> {b_name}", ""]
    if result.profile:
        lines.append(f"Profile: {len(result.profile)} changed")
        lines.extend(f"  {c.path}: {c.old} -> {c.new}" for c in result.profile)
        lines.append("")
    for header, changes in (("Situations", result.situations), ("PAT", result.pat)):
        if changes:
            lines.append(f"{header}: {len(changes)} changed")
            lines.extend(
                f"  {_situation_line(c, result.profile_type)}" for c in changes
            )
            lines.append("")
    lines.append(_summary(result))
    return "\n".join(lines)


def _situation_line(c: SituationChange, profile_type: ProfileType) -> str:
    parts: list[str] = []
    if c.stop is not None:
        parts.append(f"{c.stop.path} {c.stop.old}->{c.stop.new}")
    parts.extend(_slot_text(s, profile_type) for s in c.slots)
    return f"#{c.number}  {c.label}  | {'  '.join(parts)}"


def _slot_text(s: SlotChange, profile_type: ProfileType) -> str:
    (old_category, old_wt), (new_category, new_wt) = s.old, s.new
    if old_category == new_category:  # weight-only change
        return f"{category_label(old_category, profile_type)} {old_wt}->{new_wt}"
    old_label = category_label(old_category, profile_type)
    new_label = category_label(new_category, profile_type)
    if (
        old_label == new_label
    ):  # same display, different category (defense pass direction) — show numbers
        old_label, new_label = f"0x{old_category:02X}", f"0x{new_category:02X}"
    return f"{old_label} {old_wt} -> {new_label} {new_wt}"


def _summary(result: ProfileDiff) -> str:
    return (
        f"{count_noun(len(result.situations), 'situation')}, "
        f"{count_noun(len(result.pat), 'PAT')}, "
        f"{count_noun(len(result.profile), 'profile field')} differ."
    )


_CSV_COLUMNS = (
    "Situation", "Minutes", "Down", "To go", "Field", "Score",
    "Stop clock old", "Stop clock new",
    "Category 1 old", "Category 1 new", "Category 2 old", "Category 2 new",
    "Category 3 old", "Category 3 new",
)  # fmt: skip


def render_csv(result: ProfileDiff, a_name: str, b_name: str) -> str:
    """CSV: one row per change; whole-profile changes as a leading `#` block."""
    buf = io.StringIO()
    writer = csv.writer(buf)  # Excel-friendly \r\n line endings
    writer.writerow([f"# {a_name} -> {b_name}"])
    writer.writerows([f"# {c.path}: {c.old} -> {c.new}"] for c in result.profile)
    writer.writerow(_CSV_COLUMNS)
    writer.writerows(
        _csv_row(c, result.profile_type, pat=False) for c in result.situations
    )
    writer.writerows(_csv_row(c, result.profile_type, pat=True) for c in result.pat)
    return buf.getvalue()


def _csv_row(c: SituationChange, profile_type: ProfileType, *, pat: bool) -> list[str]:
    # Label tokens: situation = "min down yards field spread", PAT = "min spread".
    parts = c.label.split()
    if pat:
        sit, (minutes, spread), (down, yards, field) = (
            f"PAT {c.number}",
            parts,
            ("", "", ""),
        )
        stop_old = stop_new = ""
    else:
        sit, (minutes, down, yards, field, spread) = str(c.number), parts
        stop_old, stop_new = (c.stop.old, c.stop.new) if c.stop else ("", "")
    slots = ["", "", "", "", "", ""]
    for s in c.slots:
        slots[(s.slot - 1) * 2], slots[(s.slot - 1) * 2 + 1] = _slot_cells(
            s, profile_type
        )
    return [sit, minutes, down, yards, field, spread, stop_old, stop_new, *slots]


def _slot_cells(s: SlotChange, profile_type: ProfileType) -> tuple[str, str]:
    """`(old, new)` cells like `RM:8`; raw numbers when both collapse to one
    label."""
    (old_category, old_wt), (new_category, new_wt) = s.old, s.new
    old_label = category_label(old_category, profile_type)
    new_label = category_label(new_category, profile_type)
    if (
        old_category != new_category and old_label == new_label
    ):  # defense pass direction — disambiguate
        old_label, new_label = f"0x{old_category:02X}", f"0x{new_category:02X}"
    return f"{old_label}:{old_wt}", f"{new_label}:{new_wt}"


def _infer_format(output: Path) -> str | None:
    """Infer `txt`/`csv` from `output`'s extension, or None if unrecognized."""
    fmt = output.suffix.lstrip(".").lower()
    return fmt if fmt in _OUTPUT_FORMATS else None
