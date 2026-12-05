# Demo for step 6: python -m app.demo score <fasta>

from __future__ import annotations

from rich.table import Table

from app.demo.style import console
from app.pipeline.align import align
from app.pipeline.fasta import parse_fasta
from app.pipeline.mutations import call_mutations
from app.pipeline.qc import run_qc
from app.pipeline.score import score_drugs
from app.pipeline.translate import translate
from app.reference import load_reference
from app.rules import load_rules

LEVEL_STYLE = {
    "susceptible": "green",
    "potential-low": "yellow",
    "low": "yellow",
    "intermediate": "bold dark_orange",
    "high": "bold red",
}


def run(text: str) -> None:
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, load_reference())
    qc = run_qc(translation, alignment)
    report = call_mutations(translation, alignment)
    rules = load_rules()

    console.print(f"[bold]{parsed.id}[/]  {rules.name} {rules.version} ({rules.date})")
    if not qc.ok:
        console.print(f"[bold red]QC failed ({qc.check}):[/] {qc.reason} [dim]Scored anyway, for the demo.[/]")
    mutations = ", ".join(m.notation for m in report.mutations) or "none"
    console.print(f"[dim]mutations:[/] {mutations}")

    table = Table(show_edge=False, header_style="bold")
    table.add_column("drug")
    table.add_column("score", justify="right")
    table.add_column("level")
    table.add_column("contributing mutations")
    for drug in score_drugs(report, rules):
        style = LEVEL_STYLE[drug.level]
        parts = ", ".join(f"{c.mutation_id} ({c.penalty:+d})" for c in drug.contributions) or "[dim]none[/]"
        table.add_row(f"{drug.id} [dim]{drug.name}[/]", str(drug.score), f"[{style}]{drug.level}[/]", parts)
    console.print(table)
