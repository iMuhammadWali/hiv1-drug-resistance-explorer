# Shared console and colour helpers for the demo steps.

from __future__ import annotations

import sys

from rich.console import Console

# Piped output on Windows defaults to cp1252, which cannot encode box glyphs.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

console = Console()

BASE_STYLE = {"A": "green", "C": "blue", "G": "yellow", "T": "red"}
MIXED_STYLE = "bold magenta"


# Nucleotides coloured by base; mixed bases stand out in magenta.
def bases(seq: str) -> str:
    return "".join(f"[{BASE_STYLE.get(b, MIXED_STYLE)}]{b}[/]" for b in seq)
