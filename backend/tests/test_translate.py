# Step 2: translation.

from collections import Counter

import pytest

from app.pipeline.translate import CODON_TABLE, translate, translate_codon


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

def test_frame_with_fewest_stops_wins():
    # frame 0: TAA TAA ATG -> 2 stops; frame 1: AAT AAA TG -> 0; frame 2: ATA AAT G -> 0
    t = translate("TAATAAATG")
    assert t.stops_per_frame == (2, 0, 0)
    assert t.frame == 1  # first of the tied best frames
    assert t.protein == "NK" and t.leading == "T" and t.trailing == "TG"


def test_frame_0_wins_ties():
    # GAT GGT GTA A: 0 stops; frame 1 has TAA; frame 2 has none either.
    t = translate("GATGGTGTAA")
    assert t.stops_per_frame == (0, 1, 0)
    assert t.frame == 0 and t.protein == "DGV" and t.trailing == "A"


def test_codon_index_kept_for_every_amino_acid():
    t = translate("TAATAAATG")
    assert [(c.number, c.nt_index, c.bases, c.letter) for c in t.codons] == [
        (1, 1, "AAT", "N"), (2, 4, "AAA", "K"),
    ]


def test_mixture_is_kept_and_shown_as_x():
    t = translate("ATGRTGCTN")
    assert [c.aas for c in t.codons] == [("M",), ("M", "V"), ("L",)]
    assert t.protein == "MXL"
    assert [c.number for c in t.mixtures] == [2]
    assert [c.number for c in t.codons if c.has_mixed_base] == [2, 3]


# ---- real Stanford sequences ------------------------------------------------

def test_full_length_rt_subtype_c(stanford):
    t = translate(stanford("U46016"))
    assert len(t.codons) == 560 and t.trailing == ""
    assert t.protein.startswith("PISPIETV") and t.protein.endswith("KVL")
    assert t.stops == ()


@pytest.mark.parametrize("accession", ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532"])
def test_real_samples_translate_in_frame_0_without_stops(stanford, accession):
    t = translate(stanford(accession))
    assert t.frame == 0 and t.stops == ()


# Shift a real sequence by 1 or 2 bases: the same protein must come back,
# found in the shifted frame, with codon indexes pointing at the new offsets.
@pytest.mark.parametrize("prefix", ["A", "GC"])
def test_shifted_real_sample_finds_its_frame(stanford, prefix):
    seq = stanford("AF047283")
    plain, shifted = translate(seq), translate(prefix + seq)
    assert shifted.frame == len(prefix)
    assert shifted.leading == prefix
    assert shifted.protein == plain.protein
    assert shifted.codons[0].nt_index == len(prefix)
    assert shifted.codons[-1].nt_index == plain.codons[-1].nt_index + len(prefix)


def test_real_mixtures_are_not_collapsed(stanford):
    t = translate(stanford("AF088093"))
    mixtures = {c.number: (c.bases, c.aas) for c in t.mixtures}
    assert mixtures[20] == ("ARA", ("K", "R"))
    assert mixtures[179] == ("RTY", ("I", "V"))
    # Silent mixed codons stay single.
    assert t.codons[279 - 1].bases == "TTR" and t.codons[279 - 1].aas == ("L",)
