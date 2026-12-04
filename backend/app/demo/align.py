# Demo for step 3:
#   python -m app.demo align <fasta>   the input aligned to HXB2 RT, in blocks of 60
#   python -m app.demo align --toy     two tiny sequences, the DP matrix and traceback

from __future__ import annotations

from rich.panel import Panel
from rich.table import Table

from app.demo.style import MIXED_STYLE, console
from app.pipeline.align import (
    GAP, GAP_EXTEND, GAP_OPEN, AlignedColumn, Alignment, align, semi_global,
)
from app.pipeline.fasta import parse_fasta
from app.pipeline.translate import translate
from app.reference import load_reference

BLOCK = 60


def _observed(c: AlignedColumn) -> str:
    if c.is_deletion:
        return GAP
    return c.observed[0] if len(c.observed) == 1 else "X"


def _marker(c: AlignedColumn) -> str:
    if c.gap:
        return " "
    return "|" if c.is_match else "."


def _styled_observed(c: AlignedColumn) -> str:
    letter = _observed(c)
    if c.gap:
        return f"[yellow]{letter}[/]"
    if len(c.observed) > 1:
        return f"[{MIXED_STYLE}]{letter}[/]"
    if not c.is_match:
        return f"[bold red]{letter}[/]"
    return letter


def _blocks(alignment: Alignment, name: str) -> None:
    cols = alignment.columns
    for start in range(0, len(cols), BLOCK):
        chunk = cols[start:start + BLOCK]
        first, last = chunk[0].position, chunk[-1].position
        console.print(f"[dim]RT {first:>4}[/]  {''.join(c.ref_aa for c in chunk)}  [dim]{last}[/]  [dim]{name}[/]")
        console.print(f"         {''.join(_marker(c) for c in chunk)}")
        console.print(f"         {''.join(_styled_observed(c) for c in chunk)}  [dim]input[/]")
        console.print()


def _kind(c: AlignedColumn) -> str:
    if c.is_insertion:
        return "[yellow]insertion[/]"
    if c.is_deletion:
        return "[yellow]deletion[/]"
    if len(c.observed) > 1:
        return f"[{MIXED_STYLE}]mixture[/]"
    return "substitution"


def run(text: str) -> None:
    reference = load_reference()
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, reference)
    rt_range = alignment.rt_range
    gaps = sum(c.gap for c in alignment.columns)
    covered = f"{rt_range[0]}-{rt_range[1]}" if rt_range else "none"

    console.print(Panel.fit(
        f"[bold]id[/]           {parsed.id}\n"
        f"[bold]reference[/]    {reference.name} {reference.accession} (PR {len(reference.pr)} + RT {len(reference.rt)} aa)\n"
        f"[bold]frame[/]        {translation.frame}\n"
        f"[bold]score[/]        {alignment.score}  [dim](BLOSUM62, gap open {GAP_OPEN}, extend {GAP_EXTEND})[/]\n"
        f"[bold]RT covered[/]   {covered}",
        title="[green]aligned[/]",
        border_style="green",
    ))
    console.print(
        f"[dim]{len(alignment.columns)} RT columns, {len(alignment.differences)} differ from {reference.name}, "
        f"{gaps} gap columns.  | match   . mismatch   space gap   X mixture[/]\n"
    )
    _blocks(alignment, reference.name)

    if alignment.differences:
        table = Table(title=f"Differences from {reference.name}")
        table.add_column("RT", justify="right")
        table.add_column("Ref")
        table.add_column("Input")
        table.add_column("Codon", justify="right")
        table.add_column("")
        for c in alignment.differences:
            table.add_row(
                str(c.position), c.ref_aa, " / ".join(c.observed) or GAP,
                str(c.codon_index) if c.codon_index else "", _kind(c),
            )
        console.print(table)


def toy() -> None:
    query, reference = "HEAGAWGHEE", "PAWHEAE"
    dp = semi_global([(aa,) for aa in query], reference)
    on_path = set(dp.cells)
    H = dp.H

    console.print(Panel.fit(
        f"[bold]query[/]      {query}\n"
        f"[bold]reference[/]  {reference}\n"
        f"[bold]scoring[/]    BLOSUM62, gap open {GAP_OPEN}, extend {GAP_EXTEND}, free end gaps\n"
        f"[bold]score[/]      {dp.score}",
        title="[green]toy alignment[/]",
        border_style="green",
    ))

    table = Table(title="DP matrix H = max(M, Ix, Iy)   [bold green]green[/] = traceback path")
    table.add_column("")
    table.add_column("", justify="right")
    for aa in reference:
        table.add_column(aa, justify="right")
    for i in range(len(query) + 1):
        row = [query[i - 1] if i else "", ]
        for j in range(len(reference) + 1):
            value = int(H[i, j])
            text = "-inf" if value < -10 ** 7 else str(value)
            row.append(f"[bold green]{text}[/]" if (i, j) in on_path else text)
        table.add_row(*row)
    console.print(table)

    moves = []
    top, mid, bottom = [], [], []
    for qi, rj in dp.path:
        if qi is not None and rj is not None:
            moves.append(f"diag  {query[qi]}{qi + 1} with {reference[rj]}{rj + 1}")
            top.append(reference[rj])
            bottom.append(query[qi])
            mid.append("|" if query[qi] == reference[rj] else ".")
        elif rj is None:
            moves.append(f"up    {query[qi]}{qi + 1} against a gap (insertion)")
            top.append(GAP)
            bottom.append(query[qi])
            mid.append(" ")
        else:
            moves.append(f"left  {reference[rj]}{rj + 1} against a gap (deletion)")
            top.append(reference[rj])
            bottom.append(GAP)
            mid.append(" ")
    console.print("[bold]Traceback path[/], start to end:")
    for move in moves:
        console.print(f"  {move}")
    console.print()
    console.print(f"  reference  {''.join(top)}")
    console.print(f"             {''.join(mid)}")
    console.print(f"  query      {''.join(bottom)}")
