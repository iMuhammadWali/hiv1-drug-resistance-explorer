# Demo for step 4: python -m app.demo qc <fasta>

from __future__ import annotations

from rich.panel import Panel

from app.demo.style import console
from app.pipeline.align import align
from app.pipeline.fasta import parse_fasta
from app.pipeline.qc import (
    COVER_FROM, COVER_TO, MIN_IDENTITY, MIN_WINDOW_IDENTITY, WINDOW,
    run_qc, scored_columns, windows,
)
from app.pipeline.translate import translate
from app.reference import load_reference

# Nine levels: empty at 0%, full block at 100%.
BARS = " ▁▂▃▄▅▆▇█"
LINE = 60


def _bar(identity: float) -> str:
    char = BARS[round(identity * (len(BARS) - 1))]
    style = "green" if identity >= MIN_WINDOW_IDENTITY else "bold red"
    return f"[{style}]{char}[/]"


def _passes(ok: bool) -> str:
    return "[green]ok[/]" if ok else "[bold red]fails[/]"


def run(text: str) -> None:
    parsed = parse_fasta(text)
    translation = translate(parsed.sequence)
    alignment = align(translation, load_reference())
    result = run_qc(translation, alignment)
    rt = result.rt_range

    console.print(f"[bold]{parsed.id}[/]  frame {translation.frame}, {len(alignment.columns)} aligned RT columns")
    console.print(
        f"[bold]identity[/]      {result.identity:6.1%}  {_passes(result.identity >= MIN_IDENTITY)}  "
        f"[dim](minimum {MIN_IDENTITY:.0%})[/]"
    )
    start = f"at RT {result.worst_window_start}" if result.worst_window_start is not None else "(no windows)"
    console.print(
        f"[bold]worst window[/]  {result.worst_window:6.1%}  "
        f"{_passes(result.worst_window >= MIN_WINDOW_IDENTITY)}  {start}  "
        f"[dim](minimum {MIN_WINDOW_IDENTITY:.0%} over {WINDOW} columns)[/]"
    )
    covers = f"{rt[0]}-{rt[1]}" if rt else "none"
    covered = rt is not None and rt[0] <= COVER_FROM and rt[1] >= COVER_TO
    console.print(f"[bold]RT covered[/]    {covers:>6}  {_passes(covered)}  [dim](needs {COVER_FROM}-{COVER_TO})[/]")
    stops = ", ".join(map(str, translation.stops)) or "none"
    console.print(f"[bold]stop codons[/]   {stops:>6}  {_passes(not translation.stops)}")

    all_windows = windows(scored_columns(alignment))
    if all_windows:
        console.print(f"[dim]window identity, one bar per window (full = 100%, empty = 0%):[/]")
        for at in range(0, len(all_windows), LINE):
            chunk = all_windows[at:at + LINE]
            console.print(f"[dim]RT {chunk[0][0]:>4}[/]  " + "".join(_bar(i) for _, i in chunk))

    if result.ok:
        console.print(Panel.fit("OK", title="[green]QC[/]", border_style="green"))
    else:
        console.print(Panel.fit(result.reason, title=f"[red]QC: {result.check}[/]", border_style="red"))
