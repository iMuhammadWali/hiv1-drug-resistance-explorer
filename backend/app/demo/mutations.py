# Demo for step 5: python -m app.demo mutations <fasta>

from __future__ import annotations

from app.demo.style import console
from app.pipeline.align import align
from app.pipeline.fasta import parse_fasta
from app.pipeline.mutations import MAX_OPTIONS, call_mutations
from app.pipeline.translate import translate
from app.reference import load_reference


def run(text: str) -> None:
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, load_reference())
    report = call_mutations(translation, alignment)
    rt = alignment.rt_range
    covered = f"RT {rt[0]}-{rt[1]}" if rt else "no RT"
    console.print(f"[bold]{parsed.id}[/]  {covered} aligned, compared with HXB2")

    console.print(f"\n[bold]mutations[/] ({len(report.mutations)})")
    for m in report.mutations:
        style = "bold magenta" if len(m.observed) > 1 else "bold yellow"
        console.print(
            f"  [{style}]{m.notation:<14}[/] codon {m.codon}  "
            f"[dim]codon #{m.codon_index}, nt {m.nt_index}[/]"
        )
    if not report.mutations:
        console.print("  [dim]none[/]")

    console.print(f"\n[bold]indels[/] ({len(report.indels)})  [dim]scored by HIVDB indel rules[/]")
    for i in report.indels:
        console.print(f"  [cyan]{i.notation:<14}[/] {i.kind}")
    if not report.indels:
        console.print("  [dim]none[/]")

    console.print(
        f"\n[bold]ambiguous[/] ({len(report.ambiguous)})  "
        f"[dim]more than {MAX_OPTIONS} possible amino acids, ignored[/]"
    )
    for a in report.ambiguous:
        console.print(f"  [red]RT {a.position:<11}[/] codon {a.bases}  [dim]codon #{a.codon_index}, nt {a.nt_index}[/]")
    if not report.ambiguous:
        console.print("  [dim]none[/]")
