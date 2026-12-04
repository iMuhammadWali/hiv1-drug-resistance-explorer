# Shared test fixtures.

from pathlib import Path

import pytest

from app.pipeline.fasta import parse_fasta
from app.reference import load_reference

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _sequence(path: Path) -> str:
    return parse_fasta(path.read_text(encoding="utf-8")).sequence


# stanford("AF088087") -> the validated nucleotide sequence of that sample.
@pytest.fixture
def stanford():
    return lambda accession: _sequence(SAMPLES / "stanford" / f"{accession}.fasta")


# HXB2 protease + RT codons 1-240 with Y181C and M184V.
@pytest.fixture
def patient_001() -> str:
    return _sequence(SAMPLES / "altered" / "K03455_patient_001.fasta")


@pytest.fixture
def reference():
    return load_reference()
