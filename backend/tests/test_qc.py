# Step 4: quality control.

import random

import pytest

from app.pipeline.align import AlignedColumn, Alignment, align
from app.pipeline.qc import COVER_FROM, COVER_TO, WINDOW, run_qc, scored_columns, windows
from app.pipeline.translate import translate, translate_codon

PR_CODONS = 99  # patient_001 starts with 99 protease codons
REAL = ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532", "U46016"]


def qc(sequence, reference):
    translation = translate(sequence)
    return run_qc(translation, align(translation, reference))


# nt offset of the first base of an RT codon in patient_001.
def rt_codon_nt(codon: int) -> int:
    return (PR_CODONS + codon - 1) * 3


def replace_rt_codon(sequence: str, codon: int, bases: str) -> str:
    at = rt_codon_nt(codon)
    return sequence[:at] + bases + sequence[at + 3:]


# ---- accepted ----------------------------------------------------------------

def test_patient_001_passes(patient_001, reference):
    result = qc(patient_001, reference)
    assert result.ok and result.reason is None and result.check is None
    assert result.identity == pytest.approx(238 / 240)
    assert result.rt_range == (1, 240)
    assert result.worst_window >= 0.9 and result.worst_window_start is not None


@pytest.mark.parametrize("accession", REAL)
def test_real_samples_pass(stanford, reference, accession):
    result = qc(stanford(accession), reference)
    assert result.ok, result.reason
    assert result.identity > 0.85  # subtype C U46016 is ~90% identical to HXB2 (B)


def test_mixed_codon_m184_m_or_v_passes(patient_001, reference):
    seq = replace_rt_codon(patient_001, 184, "RTG")
    assert translate_codon("RTG") == ("M", "V")
    result = qc(seq, reference)
    assert result.ok
    assert result.identity == pytest.approx(239 / 240)  # 184 now matches: M is an option


def test_codon_that_may_be_a_stop_passes(patient_001, reference):
    # TAM is TAA (stop) or TAC (Tyr): not a certain stop.
    assert translate_codon("TAM") == ("*", "Y")
    assert qc(replace_rt_codon(patient_001, 150, "TAM"), reference).ok


def test_in_frame_codon_insertion_is_not_failed(patient_001, reference):
    at = rt_codon_nt(150)
    assert qc(patient_001[:at] + "GGC" + patient_001[at:], reference).ok


# ---- rejected -------------------------------------------------------------------

def test_random_dna_fails_identity(reference):
    rng = random.Random(2024)
    result = qc("".join(rng.choice("ACGT") for _ in range(600)), reference)
    assert not result.ok and result.check == "identity"
    assert result.reason == (
        "Sequence does not look like HIV-1 RT, or the reading frame is broken very early."
    )


def test_one_inserted_base_is_a_frameshift_near_it(patient_001, reference):
    at = rt_codon_nt(120)
    result = qc(patient_001[:at] + "A" + patient_001[at:], reference)
    assert not result.ok and result.check == "frameshift"
    position = int(result.reason.removeprefix("Likely frameshift near RT position ").rstrip("."))
    assert abs(position - 120) <= 3
    assert result.reason == f"Likely frameshift near RT position {position}."


def test_sequence_ending_before_rt_230_fails_coverage(stanford, reference):
    result = qc(stanford("AF047283")[:600], reference)  # RT 1-200
    assert not result.ok and result.check == "coverage"
    assert result.reason == f"Sequence must cover RT {COVER_FROM}-{COVER_TO}; covers 1-200."


# TAR is TAA or TAG, TRA is TAA or TGA: every option is a stop.
@pytest.mark.parametrize("stop", ["TAA", "TAR", "TRA"])
def test_certain_stop_codon_in_rt_fails(patient_001, reference, stop):
    assert set(translate_codon(stop)) == {"*"}
    result = qc(replace_rt_codon(patient_001, 150, stop), reference)
    assert not result.ok and result.check == "stop"
    assert result.reason == f"Stop codon at codon {PR_CODONS + 150} (RT position 150)."


# ---- trimming and order, on hand-made alignments -------------------------------

def column(position, ref, observed, gap=False):
    return AlignedColumn(position, ref, observed, position, gap)


def test_gap_columns_at_the_ends_are_not_scored():
    core = tuple(column(p, "A", ("A",)) for p in range(COVER_FROM, COVER_TO + 1))
    ends = tuple(column(p, "A", (), gap=True) for p in range(1, COVER_FROM))
    alignment = Alignment(0, ends + core)
    assert scored_columns(alignment) == core
    result = run_qc(translate("ATG" * 10), alignment)
    assert result.ok and result.identity == 1.0


def test_gap_columns_inside_count_as_not_matching():
    columns = tuple(column(p, "A", ("A",)) for p in range(COVER_FROM, COVER_TO + 1))
    gapped = columns[:10] + tuple(column(p, "A", (), gap=True) for p in range(COVER_FROM + 10, COVER_FROM + 30)) + columns[30:]
    result = run_qc(translate("ATG" * 10), Alignment(0, gapped))
    assert result.check == "frameshift"
    assert result.worst_window == 0.0 and result.worst_window_start == COVER_FROM + 10


def test_identity_is_checked_before_windows():
    columns = tuple(column(p, "A", ("W",)) for p in range(1, 300))
    result = run_qc(translate("ATG" * 10), Alignment(0, columns))
    assert result.check == "identity" and result.identity == 0.0


def test_empty_alignment_returns_a_result():
    result = run_qc(translate(""), Alignment(0, ()))
    assert not result.ok and result.check == "identity"
    assert result.rt_range is None and result.worst_window_start is None


def test_windows_slide_one_column_at_a_time(patient_001, reference):
    translation = translate(patient_001)
    all_windows = windows(scored_columns(align(translation, reference)))
    assert len(all_windows) == 240 - WINDOW + 1
