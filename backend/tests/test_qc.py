# Step 4: quality control.

import random

import pytest

from app.pipeline.align import AlignedColumn, Alignment, align
from app.pipeline.qc import MIN_WINDOW_IDENTITY, REQUIRED_RT, WINDOW, run_qc
from app.pipeline.translate import translate, translate_codon

PR_NT = 99 * 3  # patient_001 starts with 99 protease codons


def qc(sequence, reference):
    translation = translate(sequence)
    return run_qc(translation, align(translation, reference))


# nt offset of the first base of an RT codon in patient_001.
def rt_codon_nt(codon: int) -> int:
    return PR_NT + (codon - 1) * 3


# ---- accepted ----------------------------------------------------------------

@pytest.mark.parametrize("accession", ["AF047283", "AF088087", "AF088093", "U46016"])
def test_clean_and_mixed_real_samples_pass(stanford, reference, accession):
    result = qc(stanford(accession), reference)
    assert result.ok and result.reason is None and result.check is None
    assert result.identity > 0.85  # subtype C U46016 is ~90% identical to HXB2 (B)


def test_patient_001_passes(patient_001, reference):
    result = qc(patient_001, reference)
    assert result.ok
    assert result.identity == pytest.approx(238 / 240)


@pytest.mark.parametrize("prefix", ["A", "GC"])
def test_shifted_at_the_start_passes(patient_001, reference, prefix):
    assert qc(prefix + patient_001, reference).ok


# Real RT-only samples starting at RT 26 and 37 still cover 41-230.
@pytest.mark.parametrize("accession", ["AF013426", "AF090532"])
def test_rt_only_samples_covering_the_required_range_pass(stanford, reference, accession):
    assert qc(stanford(accession), reference).ok


def test_mixture_with_a_reference_option_is_a_match(patient_001, reference):
    # Turn every C of a CAx (Gln) codon in RT into Y: CAx or TAx, Gln or stop.
    seq = list(patient_001)
    changed = 0
    for codon in range(1, 241):
        at = rt_codon_nt(codon)
        if patient_001[at:at + 3] in ("CAA", "CAG"):
            seq[at] = "Y"
            changed += 1
    assert changed >= 5
    seq = "".join(seq)
    assert translate_codon("YAA") == ("*", "Q")
    result = qc(seq, reference)
    assert result.ok  # a stop-or-Gln codon is not a stop
    assert result.identity == qc(patient_001, reference).identity  # mixtures cost nothing


# ---- rejected -------------------------------------------------------------------

def test_random_dna_is_not_hiv(reference):
    rng = random.Random(2024)
    result = qc("".join(rng.choice("ACGT") for _ in range(600)), reference)
    assert not result.ok and result.check == "not_hiv"
    assert result.reason == (
        "This does not look like HIV-1 reverse transcriptase "
        "(or the reading frame is broken very early)."
    )


def test_one_deleted_base_near_rt_120_is_a_frameshift(patient_001, reference):
    at = rt_codon_nt(120)
    result = qc(patient_001[:at] + patient_001[at + 1:], reference)
    assert not result.ok and result.check == "frameshift"
    position = int(result.reason.split("near RT position ")[1].split(".")[0])
    assert abs(position - 120) <= 3
    assert result.reason == (
        f"The sequence stops matching the reference near RT position {position}. "
        "Possible frameshift."
    )


def test_inserted_stop_codon(stanford, reference):
    seq = stanford("AF047283")
    result = qc(seq[:450] + "TAA" + seq[450:], reference)  # after RT codon 150
    assert not result.ok and result.check == "stop_codon"
    assert result.reason == "Stop codon at codon 151. The sequence may be damaged."


def test_sample_ending_before_rt_230_fails_coverage(stanford, reference):
    result = qc(stanford("AF047283")[:600], reference)  # RT 1-200
    assert not result.ok and result.check == "coverage"
    assert result.reason == "Positions 41 to 230 of RT are not all covered (covered: 1 to 200)."


# ---- windows and order, on hand-made alignments ------------------------------

def column(position, ref, observed, gap=False):
    return AlignedColumn(position, ref, observed, position, gap)


def test_windows_slide_one_column_at_a_time(patient_001, reference):
    result = qc(patient_001, reference)
    assert len(result.windows) == 240 - WINDOW + 1
    assert result.windows[0][0] == 1 and result.windows[-1][0] == 240 - WINDOW + 1
    assert min(identity for _, identity in result.windows) >= MIN_WINDOW_IDENTITY


def test_gap_columns_count_as_not_matching():
    first, last = REQUIRED_RT
    columns = tuple(column(p, "A", ("A",)) for p in range(first, last + 1))
    gapped = columns[:10] + tuple(column(p, "A", (), gap=True) for p in range(first + 10, first + 30)) + columns[30:]
    translation = translate("ATG" * 10)
    result = run_qc(translation, Alignment(0, gapped))
    assert result.check == "frameshift"


def test_identity_is_checked_before_windows():
    columns = tuple(column(p, "A", ("W",)) for p in range(1, 300))
    result = run_qc(translate("ATG" * 10), Alignment(0, columns))
    assert result.check == "not_hiv" and result.identity == 0.0
