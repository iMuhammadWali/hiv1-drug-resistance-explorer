# Demo for step 2: python -m app.demo translate <fasta>

from __future__ import annotations

from rich.panel import Panel
from rich.table import Table

from app.demo.style import MIXED_STYLE, bases, console
from app.pipeline.fasta import parse_fasta
from app.pipeline.translate import STOP, Codon, translate

LINE = 60


def _protein(codons: tuple[Codon, ...]) -> str:
    out = []
    for c in codons:
        if c.is_mixture:
            out.append(f"[{MIXED_STYLE}]{c.letter}[/]")
        elif c.letter == STOP:
            out.append(f"[bold red]{STOP}[/]")
        else:
            out.append(c.letter)
    return "".join(out)


def run(text: str) -> None:
    parsed = parse_fasta(text)
    frames = [translate(parsed.sequence, frame) for frame in (0, 1, 2)]
    t = frames[0]

    console.print(Panel.fit(
        f"[bold]id[/]        {parsed.id}\n"
        f"[bold]length[/]    {parsed.length_nt:,} nt\n"
        f"[bold]frame[/]     0\n"
        f"[bold]codons[/]    {len(t.codons)}\n"
        f"[bold]leftover[/]  {len(t.trailing)} nt after the last full codon",
        title="[green]translated[/]",
        border_style="green",
    ))

    table = Table(title="Stop codons per reading frame")
    table.add_column("Frame", justify="right")
    table.add_column("Codons", justify="right")
    table.add_column("Stops", justify="right")
    for f in frames:
        style = "green" if not f.stops else "red"
        table.add_row(str(f.frame), str(len(f.codons)), f"[{style}]{len(f.stops)}[/]")
    console.print(table)

    console.print("[bold]Protein, frame 0[/]  [dim](X = mixture, * = stop)[/]")
    for start in range(0, len(t.codons), LINE):
        chunk = t.codons[start:start + LINE]
        console.print(f"[dim]{chunk[0].number:>4}[/]  {_protein(chunk)}")

    mixed = [c for c in t.codons if c.has_mixed_base]
    if mixed:
        table = Table(title="Codons with a mixed base")
        table.add_column("Codon", justify="right")
        table.add_column("nt", justify="right")
        table.add_column("Bases")
        table.add_column("Codes for")
        table.add_column("")
        for c in mixed:
            kind = f"[{MIXED_STYLE}]mixture[/]" if c.is_mixture else "[dim]silent[/]"
            table.add_row(str(c.number), str(c.nt_index + 1), bases(c.bases), " / ".join(c.aas), kind)
        console.print(table)

    console.print(
        "[dim]Codon numbers count from the start of the input. "
        "They become RT positions only after alignment.[/]"
    )
