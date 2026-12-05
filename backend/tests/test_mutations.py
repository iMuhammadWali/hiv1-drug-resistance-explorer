# Step 5: mutation calling.

import json
import re

import pytest

from app.pipeline.align import align
from app.pipeline.mutations import call_mutations
from app.pipeline.translate import translate, translate_codon
from app.reference import DEFAULT_PATH

PR_CODONS = 99  # patient_001 starts with 99 protease codons
REAL = ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532", "U46016"]
# 'M184V', or 'M184[M/V]' with two or more sorted options.
NOTATION = re.compile(r"^[A-Z]\d+([A-Z*]|\[[A-Z*](/[A-Z*])+\])$")


def report(sequence, reference):
    translation = translate(sequence)
    return call_mutations(translation, align(translation, reference))


def rt_codon_nt(codon: int) -> int:
    return (PR_CODONS + codon - 1) * 3


def replace_rt_codon(sequence: str, codon: int, bases: str) -> str:
    at = rt_codon_nt(codon)
    return sequence[:at] + bases + sequence[at + 3:]


def test_patient_001_has_exactly_y181c_and_m184v(patient_001, reference):
    result = report(patient_001, reference)
    assert [(m.notation, m.codon_index) for m in result.mutations] == [("Y181C", 280), ("M184V", 283)]
    y181c, m184v = result.mutations
    assert (y181c.ref_aa, y181c.observed, y181c.codon) == ("Y", ("C",), "TGT")
    assert m184v.nt_index == rt_codon_nt(184)
    assert result.indels == () and result.ambiguous == ()


def test_clean_hxb2_has_no_mutations(reference):
    genes = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))["genes"]
    result = report(genes["PR"]["nucleotides"] + genes["RT"]["nucleotides"], reference)
    assert result.mutations == () and result.indels == () and result.ambiguous == ()


def test_mixture_with_the_reference_is_reported(patient_001, reference):
    result = report(replace_rt_codon(patient_001, 184, "RTG"), reference)
    notations = [m.notation for m in result.mutations]
    assert notations == ["Y181C", "M184[M/V]"]
    assert result.mutations[1].observed == ("M", "V")


def test_three_base_deletion_is_an_indel(patient_001, reference):
    at = rt_codon_nt(150)
    result = report(patient_001[:at] + patient_001[at + 3:], reference)
    assert [i.kind for i in result.indels] == ["deletion"]
    assert re.fullmatch(r"\d+del", result.indels[0].notation)
    assert abs(result.indels[0].position - 150) <= 2
    assert [m.notation for m in result.mutations] == ["Y181C", "M184V"]


def test_three_base_insertion_is_an_indel(patient_001, reference):
    at = rt_codon_nt(151)
    result = report(patient_001[:at] + "GGC" + patient_001[at:], reference)
    assert [i.kind for i in result.indels] == ["insertion"]
    indel = result.indels[0]
    assert indel.inserted == (("G",),)
    assert indel.notation == f"{indel.position}_{indel.position + 1}insG"
    assert abs(indel.position - 150) <= 2
    assert [m.notation for m in result.mutations] == ["Y181C", "M184V"]


def test_codon_with_five_or_more_options_is_ambiguous(patient_001, reference):
    assert len(translate_codon("NNN")) > 4
    result = report(replace_rt_codon(patient_001, 150, "NNN"), reference)
    assert [(a.position, a.bases) for a in result.ambiguous] == [(150, "NNN")]
    assert 150 not in [m.position for m in result.mutations]


def test_stop_only_codon_is_not_a_mutation(patient_001, reference):
    result = report(replace_rt_codon(patient_001, 150, "TAA"), reference)
    assert [m.notation for m in result.mutations] == ["Y181C", "M184V"]


@pytest.mark.parametrize("accession", REAL)
def test_real_samples_give_valid_sorted_notations(stanford, reference, accession):
    result = report(stanford(accession), reference)
    assert result.mutations
    for m in result.mutations:
        assert NOTATION.match(m.notation), m.notation
        assert m.observed != (m.ref_aa,)
    for items in (result.mutations, result.indels, result.ambiguous):
        positions = [item.position for item in items]
        assert positions == sorted(positions)
