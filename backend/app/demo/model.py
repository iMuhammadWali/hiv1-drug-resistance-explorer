# Demo for step 6b: python -m app.demo model <fasta>
# Our own model next to HIVDB, drug by drug.

from __future__ import annotations

from rich.table import Table

from app.demo.score import LEVEL_STYLE
from app.demo.style import console
from app.model import load_model
from app.pipeline.align import align
from app.pipeline.fasta import parse_fasta
from app.pipeline.mutations import call_mutations
from app.pipeline.qc import run_qc
from app.pipeline.score import score_drugs
from app.pipeline.score_model import score_model
from app.pipeline.translate import translate
from app.reference import load_reference
from app.rules import load_rules


def run(text: str) -> None:
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, load_reference())
    qc = run_qc(translation, alignment)
    report = call_mutations(translation, alignment)
    rules, model = load_rules(), load_model()

    console.print(f"[bold]{parsed.id}[/]  model {model.version} (trained {model.trained}) vs {rules.name} {rules.version}")
    if not qc.ok:
        console.print(f"[bold red]QC failed ({qc.check}):[/] {qc.reason} [dim]Scored anyway, for the demo.[/]")
    mutations = ", ".join(m.notation for m in report.mutations) or "none"
    console.print(f"[dim]mutations:[/] {mutations}")

    weights = {d.id: d.weights for d in model.drugs}
    table = Table(show_edge=False, header_style="bold")
    table.add_column("drug")
    table.add_column("predicted fold", justify="right")
    table.add_column("our level")
    table.add_column("HIVDB level")
    table.add_column("weights used (log10 fold)")
    for ours, hivdb in zip(score_model(report, model), score_drugs(report, rules)):
        used = [
            f"{m.notation} ({weights[ours.id][(m.position, aa)]:+.2f})"
            for m in report.mutations for aa in m.observed
            if (m.position, aa) in weights[ours.id] and aa != m.ref_aa
        ]
        table.add_row(
            ours.id, f"{ours.fold:.1f}x",
            f"[{LEVEL_STYLE[ours.level]}]{ours.level}[/]", f"[{LEVEL_STYLE[hivdb.level]}]{hivdb.level}[/]",
            ", ".join(used) or "[dim]none[/]",
        )
    console.print(table)
