# Demo for step 1: python -m app.demo validate <fasta>

from __future__ import annotations

from collections import Counter

from rich.panel import Panel
from rich.table import Table

from app.demo.style import MIXED_STYLE, bases, console
from app.pipeline.fasta import MIXED, parse_fasta

SHOW_MIXED = 20


def run(text: str) -> None:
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
        table.add_row(bases(base), str(n), f"{100 * n / parsed.length_nt:.1f}")
    console.print(table)

    if parsed.ambiguous:
        shown = ", ".join(f"[{MIXED_STYLE}]{b}[/]@{pos}" for pos, b in parsed.ambiguous[:SHOW_MIXED])
        more = len(parsed.ambiguous) - SHOW_MIXED
        console.print(f"[dim]mixed bases[/]  {shown}" + (f" [dim]... +{more} more[/]" if more > 0 else ""))
    for warning in parsed.warnings:
        console.print(f"[yellow]warning:[/] {warning}")

    console.print(f"[dim]first 60 nt[/]  {bases(parsed.sequence[:60])}")
