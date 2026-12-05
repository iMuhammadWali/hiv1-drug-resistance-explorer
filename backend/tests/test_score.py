# Step 6: resistance scoring.
#
# Expected numbers are HIVDB 10.2 values; the single-mutation ones were also
# checked against Stanford's own engine (hivdb.stanford.edu/graphql) when
# rules.json was built. Tests stay offline.

import json
import re

import pytest

from app.pipeline.align import align
from app.pipeline.mutations import Mutation, MutationReport, call_mutations
from app.pipeline.score import level_for, score_drugs
from app.pipeline.translate import translate
from app.reference import DEFAULT_PATH as REFERENCE_PATH
from app.rules import load_rules, parse_condition

DRUGS = ["3TC", "FTC", "TDF", "EFV", "NVP"]
_NOTATION = re.compile(r"([A-Z])(\d+)(?:([A-Z*])|\[([A-Z*/]+)\])")


# report("K103N", "M184[M/V]") -> a MutationReport holding those mutations.
def report(*notations: str) -> MutationReport:
    mutations = []
    for text in notations:
        ref, position, single, mixed = _NOTATION.fullmatch(text).groups()
        observed = (single,) if single else tuple(sorted(mixed.split("/")))
        mutations.append(Mutation(int(position), ref, observed, text, 0, 0, "NNN"))
    return MutationReport(tuple(sorted(mutations, key=lambda m: m.position)), (), ())


def scores(*notations: str) -> dict[str, int]:
    return {d.id: d.score for d in score_drugs(report(*notations), load_rules())}


def levels(*notations: str) -> dict[str, str]:
    return {d.id: d.level for d in score_drugs(report(*notations), load_rules())}


def test_rules_cover_the_five_drugs_in_order():
    rules = load_rules()
    assert (rules.name, rules.version) == ("HIVDB", "10.2")
    assert [d.id for d in rules.drugs] == DRUGS


def test_k103n_alone():
    assert scores("K103N") == {"3TC": 0, "FTC": 0, "TDF": 0, "EFV": 60, "NVP": 60}


def test_k65r_alone():
    result = scores("K65R")
    assert result["TDF"] == 45 and result["3TC"] == 15


def test_m184v_alone():
    result = levels("M184V")
    assert result["3TC"] == result["FTC"] == "high"
    assert scores("M184V")["TDF"] == -10  # negative scores are kept
    assert result["TDF"] == "susceptible"


# Mixture rule (Stanford's engine): the wildtype is dropped and the mutant
# option with the largest penalty is scored, negative penalties included.
def test_mixture_k103_k_or_n_scores_like_k103n():
    assert scores("K103[K/N]") == scores("K103N")


def test_mixture_with_wildtype_keeps_a_negative_penalty():
    # The engine gives TDF -10 for an RTG codon at 184 (the docs would say 0).
    assert scores("M184[M/V]") == scores("M184V")
    assert scores("M184[M/V]")["TDF"] == -10


def test_mixture_of_two_scored_options_takes_the_larger():
    # TDF: 65N scores 30, 65R scores 45; one MAX group, so not 75.
    assert scores("K65[N/R]")["TDF"] == 45


def test_stop_inside_a_mixture_is_ignored():
    assert scores("K103[*/N]") == scores("K103N")


def test_unknown_mutation_scores_zero():
    assert scores("A3C") == {d: 0 for d in DRUGS}
    assert all(not d.contributions for d in score_drugs(report("A3C"), load_rules()))


def test_combination_penalty_is_added_and_named():
    # TDF: 41L 5 + 215Y 10 + (41L AND 215FY) 10 = 25
    drugs = {d.id: d for d in score_drugs(report("M41L", "T215Y"), load_rules())}
    assert drugs["TDF"].score == 25
    assert ("M41L + T215Y", 10) in [(c.mutation_id, c.penalty) for c in drugs["TDF"].contributions]


@pytest.mark.parametrize("mutations", [("K65R",), ("M184V",), ("M41L", "L210W", "T215Y"), ("K65[K/R]", "M184[M/V]")])
def test_ftc_always_equals_3tc(mutations):
    result = scores(*mutations)
    assert result["FTC"] == result["3TC"]


@pytest.mark.parametrize("score, level", [
    (-10, "susceptible"), (9, "susceptible"), (10, "potential-low"), (14, "potential-low"),
    (15, "low"), (29, "low"), (30, "intermediate"), (59, "intermediate"), (60, "high"), (120, "high"),
])
def test_level_boundaries(score, level):
    assert level_for(score) == level


def test_no_rule_names_an_hxb2_residue(reference):
    for drug in load_rules().drugs:
        for term in drug.terms:
            for entry in term:
                for c in entry.conditions:
                    assert reference.rt[c.position - 1] not in c.aas


def test_parse_condition_rejects_junk():
    with pytest.raises(ValueError):
        parse_condition("K103N")


def pipeline_scores(sequence, reference):
    translation = translate(sequence)
    mutations = call_mutations(translation, align(translation, reference))
    return score_drugs(mutations, load_rules())


def test_patient_001_end_to_end(patient_001, reference, capsys):
    drugs = pipeline_scores(patient_001, reference)
    with capsys.disabled():
        print()
        for d in drugs:
            print(f"    {d.id:4} {d.score:>4}  {d.level:<14} {[(c.mutation_id, c.penalty) for c in d.contributions]}")
    assert {d.id: (d.score, d.level) for d in drugs} == {
        "3TC": (60, "high"), "FTC": (60, "high"), "TDF": (-10, "susceptible"),
        "EFV": (30, "intermediate"), "NVP": (60, "high"),
    }


# Indels, built from clean HXB2 PR + RT. Expected scores and contributions are
# what hivdb.stanford.edu/graphql returned for these exact sequences
# (it names them T69ins and D67del).
def hxb2_rt_edit(edit) -> str:
    genes = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))["genes"]
    return genes["PR"]["nucleotides"] + edit(genes["RT"]["nucleotides"])


def nt(codon: int) -> int:
    return (codon - 1) * 3


INDEL_CASES = {
    "insertion after 69": (
        lambda rt: rt[:nt(70)] + "AGT" + rt[nt(70):],
        {"3TC": 30, "FTC": 30, "TDF": 60, "EFV": 0, "NVP": 0},
        {"3TC": [("69ins", 30)], "TDF": [("69ins", 60)]},
    ),
    "deletion of 67": (
        lambda rt: rt[:nt(67)] + rt[nt(68):],
        {"3TC": 15, "FTC": 15, "TDF": 15, "EFV": 0, "NVP": 0},
        {"3TC": [("67del", 15)], "TDF": [("67del", 15)]},
    ),
    "insertion after 69 with M184V": (
        lambda rt: rt[:nt(70)] + "AGT" + rt[nt(70):nt(184)] + "GTG" + rt[nt(185):],
        {"3TC": 90, "FTC": 90, "TDF": 60, "EFV": 0, "NVP": 0},
        {"TDF": [("69ins", 60), ("M184V", -10), ("69ins + M184V", 10)]},
    ),
}


@pytest.mark.parametrize("case", INDEL_CASES)
def test_indels_score_like_stanford(reference, case):
    edit, expected, contributions = INDEL_CASES[case]
    drugs = {d.id: d for d in pipeline_scores(hxb2_rt_edit(edit), reference)}
    assert {k: d.score for k, d in drugs.items()} == expected
    for drug, parts in contributions.items():
        assert sorted((c.mutation_id, c.penalty) for c in drugs[drug].contributions) == sorted(parts)


@pytest.mark.parametrize("accession", ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532", "AF169084", "U46016"])
def test_real_samples_score_without_errors(stanford, reference, accession):
    drugs = pipeline_scores(stanford(accession), reference)
    assert [d.id for d in drugs] == DRUGS
    for d in drugs:
        assert d.score == sum(c.penalty for c in d.contributions)
        assert d.level == level_for(d.score)
