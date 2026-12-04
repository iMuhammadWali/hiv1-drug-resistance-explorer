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
    t = translate(parsed.sequence)

    console.print(Panel.fit(
        f"[bold]id[/]        {parsed.id}\n"
        f"[bold]length[/]    {parsed.length_nt:,} nt\n"
        f"[bold]frame[/]     {t.frame}  [dim]({len(t.leading)} nt skipped at the start)[/]\n"
        f"[bold]codons[/]    {len(t.codons)}\n"
        f"[bold]leftover[/]  {len(t.trailing)} nt after the last full codon",
        title="[green]translated[/]",
        border_style="green",
    ))

    table = Table(title="Stop codons per reading frame")
    table.add_column("Frame", justify="right")
    table.add_column("Stops", justify="right")
    table.add_column("")
    for frame, stops in enumerate(t.stops_per_frame):
        style = "green" if not stops else "red"
        chosen = "[bold green]chosen[/]" if frame == t.frame else ""
        table.add_row(str(frame), f"[{style}]{stops}[/]", chosen)
    console.print(table)

    console.print(f"[bold]Protein, frame {t.frame}[/]  [dim](X = mixture, * = stop)[/]")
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
