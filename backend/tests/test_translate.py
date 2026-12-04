# Step 2: translation.

from collections import Counter
from pathlib import Path

import pytest

from app.fasta import parse_fasta
from app.translate import CODON_TABLE, translate, translate_codon

SAMPLES = Path(__file__).resolve().parent.parent / "samples" / "stanford"


def sample(accession: str) -> str:
    return parse_fasta((SAMPLES / f"{accession}.fasta").read_text(encoding="utf-8")).sequence


# ---- genetic code ------------------------------------------------------------

# Codons per amino acid in the standard code. Catches any typo in the table.
def test_codon_table_degeneracy():
    expected = {
        "L": 6, "S": 6, "R": 6,
        "A": 4, "G": 4, "P": 4, "T": 4, "V": 4,
        "I": 3, "*": 3,
        "F": 2, "Y": 2, "H": 2, "Q": 2, "N": 2, "K": 2, "D": 2, "E": 2, "C": 2,
        "M": 1, "W": 1,
    }
    assert len(CODON_TABLE) == 64
    assert Counter(CODON_TABLE.values()) == expected


@pytest.mark.parametrize("codon, aa", [
    ("ATG", "M"), ("TGG", "W"), ("TAA", "*"), ("TAG", "*"), ("TGA", "*"),
    ("TAT", "Y"), ("TGT", "C"), ("GTG", "V"), ("AAA", "K"), ("AAC", "N"),
])
def test_known_codons(codon, aa):
    assert CODON_TABLE[codon] == aa
    assert translate_codon(codon) == (aa,)


# ---- mixed bases ---------------------------------------------------------------

@pytest.mark.parametrize("codon, aas", [
    ("CTN", ("L",)),          # silent: every expansion is Leu
    ("GGN", ("G",)),
    ("TTR", ("L",)),          # TTA, TTG
    ("RTG", ("M", "V")),      # ATG, GTG
    ("ATR", ("I", "M")),      # ATA, ATG
    ("ARA", ("K", "R")),      # AAA, AGA
    ("YAA", ("*", "Q")),      # TAA, CAA: stop or Gln
    ("TAR", ("*",)),          # TAA, TAG: both stop
])
def test_mixed_codons(codon, aas):
    assert translate_codon(codon) == aas


def test_fully_unknown_codon_lists_everything():
    assert translate_codon("NNN") == tuple(sorted(set(CODON_TABLE.values())))


def test_lowercase_codon():
    assert translate_codon("rtg") == ("M", "V")


@pytest.mark.parametrize("codon", ["AT", "ATGC", "AT-", "ATX"])
def test_bad_codon(codon):
    with pytest.raises(ValueError):
        translate_codon(codon)


# ---- whole sequences -----------------------------------------------------------

def test_translate_frames_and_leftovers():
    seq = "GATGGTGTAA"  # 10 nt
    f0 = translate(seq, 0)
    assert f0.protein == "DGV" and f0.leading == "" and f0.trailing == "A"
    f1 = translate(seq, 1)
    assert f1.protein == "MV*" and f1.leading == "G" and f1.trailing == ""
    assert f1.stops == (3,)
    f2 = translate(seq, 2)
    assert f2.protein == "WC" and f2.leading == "GA" and f2.trailing == "AA"


def test_codon_positions_point_into_the_input():
    t = translate("GATGGTGTAA", 1)
    assert [(c.number, c.nt_index, c.bases) for c in t.codons] == [
        (1, 1, "ATG"), (2, 4, "GTG"), (3, 7, "TAA"),
    ]


def test_mixture_is_kept_and_shown_as_x():
    t = translate("ATGRTGCTN")
    assert [c.aas for c in t.codons] == [("M",), ("M", "V"), ("L",)]
    assert t.protein == "MXL"
    assert [c.number for c in t.mixtures] == [2]
    assert [c.number for c in t.codons if c.has_mixed_base] == [2, 3]


def test_bad_frame():
    with pytest.raises(ValueError):
        translate("ATG", 3)


# ---- real Stanford sequences ------------------------------------------------

def test_full_length_rt_subtype_c():
    t = translate(sample("U46016"))
    assert len(t.codons) == 560 and t.trailing == ""
    assert t.protein.startswith("PISPIETV") and t.protein.endswith("KVL")
    assert t.stops == ()


@pytest.mark.parametrize("accession", ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532"])
def test_real_samples_have_no_stops_in_frame_0(accession):
    assert translate(sample(accession)).stops == ()


def test_real_mixtures_are_not_collapsed():
    t = translate(sample("AF088093"))
    mixtures = {c.number: (c.bases, c.aas) for c in t.mixtures}
    assert mixtures[20] == ("ARA", ("K", "R"))
    assert mixtures[179] == ("RTY", ("I", "V"))
    # Silent mixed codons stay single.
    assert t.codons[279 - 1].bases == "TTR" and t.codons[279 - 1].aas == ("L",)
