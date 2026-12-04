# Readable, coloured walkthrough of each pipeline step.
#
#     python -m app.demo <step> <fasta>
#
# One module per step in this package, registered in STEPS. Demo code only
# prints; all logic lives in app.pipeline.

from __future__ import annotations

import sys
from pathlib import Path

from rich.panel import Panel

from app.demo import translate, validate
from app.demo.style import console
from app.pipeline.fasta import FastaError

STEPS = {
    "validate": validate.run,
    "translate": translate.run,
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
