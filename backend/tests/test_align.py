# Step 3: alignment.

import random

import pytest

from app.pipeline.align import GAP_EXTEND, GAP_OPEN, align, semi_global
from app.pipeline.blosum62 import score as blosum
from app.pipeline.translate import translate

AAS = "ACDEFGHIKLMNPQRSTVWY"


def single(protein: str) -> list[tuple[str, ...]]:
    return [(aa,) for aa in protein]


# The same recurrences written cell by cell, with no vector tricks.
def naive_score(query, reference) -> int:
    n, m, neg = len(query), len(reference), -(10 ** 9)
    M = [[neg] * (m + 1) for _ in range(n + 1)]
    X = [[neg] * (m + 1) for _ in range(n + 1)]
    Y = [[neg] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        M[0][j] = 0
    for i in range(n + 1):
        M[i][0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = max(blosum(o, reference[j - 1]) for o in query[i - 1])
            M[i][j] = s + max(M[i - 1][j - 1], X[i - 1][j - 1], Y[i - 1][j - 1])
            X[i][j] = max(M[i - 1][j] + GAP_OPEN, X[i - 1][j] + GAP_EXTEND, Y[i - 1][j] + GAP_OPEN)
            Y[i][j] = max(M[i][j - 1] + GAP_OPEN, Y[i][j - 1] + GAP_EXTEND, X[i][j - 1] + GAP_OPEN)
    H = lambda i, j: max(M[i][j], X[i][j], Y[i][j])
    return max(max(H(n, j) for j in range(m + 1)), max(H(i, m) for i in range(n + 1)))


# Score a traceback path from scratch: substitutions plus affine gap runs.
def path_score(dp, query, reference) -> int:
    total, run = 0, None
    for qi, rj in dp.path:
        kind = "ins" if rj is None else "del" if qi is None else None
        if kind is None:
            total += max(blosum(o, reference[rj]) for o in query[qi])
        else:
            total += GAP_EXTEND if kind == run else GAP_OPEN
        run = kind
    return total


# ---- the DP itself ------------------------------------------------------------

def test_matches_naive_dp_on_random_sequences():
    rng = random.Random(7)
    for _ in range(150):
        ref = "".join(rng.choice(AAS) for _ in range(rng.randint(1, 25)))
        query = [
            tuple(sorted(set(rng.sample(AAS, rng.choice([1, 1, 1, 2])))))
            for _ in range(rng.randint(1, 25))
        ]
        dp = semi_global(query, ref)
        assert dp.score == naive_score(query, ref)
        assert path_score(dp, query, ref) == dp.score


def test_toy_example_path_rescores_to_its_score():
    query, ref = single("HEAGAWGHEE"), "PAWHEAE"
    dp = semi_global(query, ref)
    assert dp.score == naive_score(query, ref) == 15
    assert path_score(dp, query, ref) == dp.score


def test_identical_sequences_align_end_to_end(reference):
    rt = reference.rt[:80]
    dp = semi_global(single(rt), rt)
    assert dp.path == tuple((k, k) for k in range(80))
    assert dp.score == sum(blosum(aa, aa) for aa in rt)


def test_end_gaps_are_free_on_both_sides(reference):
    rt = reference.rt
    # Query inside the reference: unaligned reference ends cost nothing.
    inner = rt[100:160]
    dp = semi_global(single(inner), rt)
    assert dp.path == tuple((k, 100 + k) for k in range(60))
    assert dp.score == sum(blosum(aa, aa) for aa in inner)
    # Reference inside the query: unaligned query ends cost nothing.
    dp = semi_global(single("WWWWW" + rt[:40] + "WWWWW"), rt[:40])
    assert dp.path == tuple((5 + k, k) for k in range(40))


def test_deletion_is_one_affine_gap(reference):
    rt = reference.rt[:90]
    query = rt[:40] + rt[43:]  # residues 41-43 deleted
    dp = semi_global(single(query), rt)
    deleted = [rj for qi, rj in dp.path if qi is None]
    assert deleted == [40, 41, 42]
    assert dp.score == sum(blosum(aa, aa) for aa in query) + GAP_OPEN + 2 * GAP_EXTEND


def test_mixture_scores_with_its_best_option():
    dp = semi_global([("M", "V")], "M")
    assert dp.score == blosum("M", "M")
    dp = semi_global([("M", "V")], "V")
    assert dp.score == blosum("V", "V")


# ---- align(): RT columns ----------------------------------------------------

def test_patient_001_differs_only_at_181_and_184(patient_001, reference):
    alignment = align(translate(patient_001), reference)
    assert not any(c.gap for c in alignment.columns)
    assert alignment.rt_range == (1, 240)
    assert [c.position for c in alignment.columns] == list(range(1, 241))
    assert [(c.position, c.ref_aa, c.observed) for c in alignment.differences] == [
        (181, "Y", ("C",)),
        (184, "M", ("V",)),
    ]


def test_protease_columns_are_dropped(patient_001, reference):
    columns = align(translate(patient_001), reference).columns
    # The input starts with 99 protease codons, so RT 1 is codon 100.
    assert columns[0].position == 1 and columns[0].codon_index == 100
    assert columns[180].position == 181 and columns[180].codon_index == 280


@pytest.mark.parametrize("prefix", ["A", "GC"])
def test_shifted_input_gives_the_same_alignment(patient_001, reference, prefix):
    plain = align(translate(patient_001), reference)
    shifted = align(translate(prefix + patient_001), reference)
    assert shifted.columns == plain.columns


# RT coverage agrees with the P1-P560 columns of Stanford's RT.txt.
@pytest.mark.parametrize("accession, rt_range", [
    ("AF013426", (26, 242)),
    ("AF090532", (37, 245)),
    ("AF047283", (1, 303)),
    ("U46016", (1, 560)),
])
def test_rt_only_sample_starts_at_the_right_position(stanford, reference, accession, rt_range):
    alignment = align(translate(stanford(accession)), reference)
    assert alignment.rt_range == rt_range
    assert alignment.columns[0].codon_index == 1


def test_insertion_is_listed_after_its_rt_position(reference):
    from app.pipeline.translate import Codon, Translation

    rt = reference.rt[:100]
    protein = rt[:69] + "SS" + rt[69:]  # two residues inserted after RT 69
    codons = tuple(Codon(k + 1, 3 * k, "NNN", (aa,)) for k, aa in enumerate(protein))
    translation = Translation(0, codons, "", "", (0, 0, 0))
    columns = align(translation, reference).columns
    inserted = [c for c in columns if c.is_insertion]
    assert [(c.position, c.observed, c.codon_index, c.gap) for c in inserted] == [
        (69, ("S",), 70, True),
        (69, ("S",), 71, True),
    ]
    assert not any(c.gap for c in columns if not c.is_insertion)
