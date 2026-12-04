# Readable, coloured walkthrough of each pipeline step.
#
#     python -m app.demo <step> <fasta>
#
# Each step is one function below, registered in STEPS. Demo code only prints;
# all logic lives in the pure modules it calls.

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from app.fasta import MIXED, FastaError, parse_fasta

# Piped output on Windows defaults to cp1252, which cannot encode box glyphs.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

console = Console()

BASE_STYLE = {"A": "green", "C": "blue", "G": "yellow", "T": "red"}


def _coloured(seq: str) -> str:
    return "".join(f"[{BASE_STYLE.get(b, 'bold magenta')}]{b}[/]" for b in seq)


def demo_validate(text: str) -> None:
    parsed = parse_fasta(text)

    console.print(Panel.fit(
        f"[bold]id[/]         {parsed.id}\n"
        f"[bold]length[/]     {parsed.length_nt:,} nt\n"
        f"[bold]ambiguous[/]  {parsed.ambiguous_count}",
        title="[green]valid FASTA[/]",
        border_style="green",
    ))

    counts = Counter(parsed.sequence)
    table = Table(title="Base composition")
    table.add_column("Base")
    table.add_column("Count", justify="right")
    table.add_column("%", justify="right")
    for base in "ACGT" + "".join(sorted(b for b in counts if b in MIXED)):
        n = counts[base]
        table.add_row(_coloured(base), str(n), f"{100 * n / parsed.length_nt:.1f}")
    console.print(table)

    if parsed.ambiguous:
        shown = ", ".join(f"[bold magenta]{b}[/]@{pos}" for pos, b in parsed.ambiguous[:20])
        more = len(parsed.ambiguous) - 20
        console.print(f"[dim]mixed bases[/]  {shown}" + (f" [dim]... +{more} more[/]" if more > 0 else ""))
    for warning in parsed.warnings:
        console.print(f"[yellow]warning:[/] {warning}")

    console.print(f"[dim]first 60 nt[/]  {_coloured(parsed.sequence[:60])}")


STEPS = {
    "validate": demo_validate,
}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in STEPS:
        console.print(f"[bold]usage:[/] python -m app.demo <{'|'.join(STEPS)}> <fasta>")
        return 2

    step, path = argv
    console.rule(f"[bold]step: {step}[/]  [dim]{path}[/]")
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as err:
        console.print(f"[red]Cannot read {path}: {err.strerror}[/]")
        return 2

    try:
        STEPS[step](text)
    except FastaError as err:
        console.print(Panel.fit(str(err), title="[red]rejected[/]", border_style="red"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
