# Demo for step 4: python -m app.demo qc <fasta>

from __future__ import annotations

from rich.panel import Panel

from app.demo.style import console
from app.pipeline.align import align
from app.pipeline.fasta import parse_fasta
from app.pipeline.qc import MIN_IDENTITY, MIN_WINDOW_IDENTITY, REQUIRED_RT, WINDOW, run_qc
from app.pipeline.translate import translate
from app.reference import load_reference

# Nine levels: empty at 0%, full block at 100%.
BARS = " ▁▂▃▄▅▆▇█"
LINE = 60


def _bar(identity: float) -> str:
    char = BARS[round(identity * (len(BARS) - 1))]
    style = "green" if identity >= MIN_WINDOW_IDENTITY else "bold red"
    return f"[{style}]{char}[/]"


def run(text: str) -> None:
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, load_reference())
    result = run_qc(translation, alignment)
    rt_range = alignment.rt_range
    covered = f"{rt_range[0]}-{rt_range[1]}" if rt_range else "none"

    console.print(
        f"[bold]{parsed.id}[/]  frame {translation.frame}, "
        f"{len(alignment.columns)} aligned RT columns, RT covered {covered}"
    )
    style = "green" if result.identity >= MIN_IDENTITY else "bold red"
    console.print(
        f"[bold]overall identity[/]  [{style}]{result.identity:.1%}[/]  "
        f"[dim](minimum {MIN_IDENTITY:.0%})[/]"
    )

    if result.windows:
        lowest = min(result.windows, key=lambda w: w[1])
        console.print(
            f"[bold]windows[/]           {len(result.windows)} windows of {WINDOW} columns, "
            f"lowest {lowest[1]:.0%} at RT {lowest[0]}  [dim](minimum {MIN_WINDOW_IDENTITY:.0%}; "
            f"one bar per window, full = 100%, empty = 0%)[/]"
        )
        for start in range(0, len(result.windows), LINE):
            chunk = result.windows[start:start + LINE]
            bars = "".join(_bar(identity) for _, identity in chunk)
            console.print(f"[dim]RT {chunk[0][0]:>4}[/]  {bars}")
    else:
        console.print("[bold]windows[/]           none: no RT columns aligned")

    console.print(f"[dim]required coverage: RT {REQUIRED_RT[0]}-{REQUIRED_RT[1]}[/]")
    if result.ok:
        console.print(Panel.fit("OK", title="[green]QC[/]", border_style="green"))
    else:
        console.print(Panel.fit(result.reason, title=f"[red]QC: {result.check}[/]", border_style="red"))
