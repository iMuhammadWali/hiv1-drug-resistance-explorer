# Demo for step 7: python -m app.demo analyze <fasta>
# Prints the AnalysisResponse JSON that POST /analyze will return.

from __future__ import annotations

import json

from app.demo.style import console
from app.pipeline.analyze import analyze


def run(text: str) -> None:
    console.print_json(json.dumps(analyze(text)))
