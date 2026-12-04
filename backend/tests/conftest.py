# Shared test fixtures.

from pathlib import Path

import pytest

from app.pipeline.fasta import parse_fasta

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


# stanford("AF088087") -> the validated nucleotide sequence of that sample.
@pytest.fixture
def stanford():
    def load(accession: str) -> str:
        text = (SAMPLES / "stanford" / f"{accession}.fasta").read_text(encoding="utf-8")
        return parse_fasta(text).sequence
    return load
