# Readable, coloured walkthrough of each pipeline step.
#
#     python -m app.demo <step> <fasta>
#     python -m app.demo <step> --toy      (steps that have a worked toy example)
#
# One module per step in this package, registered in STEPS. Demo code only
# prints; all logic lives in app.pipeline.

from __future__ import annotations

import sys
from pathlib import Path

from rich.panel import Panel

from app.demo import align, analyze, model, mutations, qc, score, translate, validate
from app.demo.style import console
from app.pipeline.analyze import AnalysisError
from app.pipeline.fasta import FastaError

STEPS = {
    "validate": validate.run,
    "translate": translate.run,
    "align": align.run,
    "qc": qc.run,
    "mutations": mutations.run,
    "score": score.run,
    "model": model.run,
    "analyze": analyze.run,
}

TOYS = {
    "align": align.toy,
}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in STEPS:
        console.print(f"[bold]usage:[/] python -m app.demo <{'|'.join(STEPS)}> <fasta>")
        console.print(f"       python -m app.demo <{'|'.join(TOYS)}> --toy")
        return 2

    step, arg = argv
    if arg == "--toy":
        if step not in TOYS:
            console.print(f"[red]No toy example for {step}.[/]")
            return 2
        console.rule(f"[bold]step: {step}[/]  [dim]toy example[/]")
        TOYS[step]()
        return 0

    console.rule(f"[bold]step: {step}[/]  [dim]{arg}[/]")
    try:
        text = Path(arg).read_text(encoding="utf-8")
    except OSError as err:
        console.print(f"[red]Cannot read {arg}: {err.strerror}[/]")
        return 2

    try:
        STEPS[step](text)
    except FastaError as err:
        console.print(Panel.fit(str(err), title="[red]rejected[/]", border_style="red"))
        return 1
    except AnalysisError as err:
        console.print(Panel.fit(err.message, title=f"[red]rejected: {err.code}[/]", border_style="red"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
