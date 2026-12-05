# Step 7: the whole pipeline, shaped like AnalysisResponse (frontend types.ts).

import json

import pytest

from app.pipeline.analyze import DELETED_CODON, AnalysisError, analyze
from app.reference import DEFAULT_PATH as REFERENCE_PATH
from tests.conftest import SAMPLES

ACCEPTED = ["AF013426", "AF047283", "AF088087", "AF088093", "AF090532", "U46016"]
LEVELS = {"susceptible", "potential-low", "low", "intermediate", "high"}


def fasta(seq: str, name: str = "sample") -> str:
    return f">{name}\n{seq}\n"


def file_text(*parts: str) -> str:
    return SAMPLES.joinpath(*parts).read_text(encoding="utf-8")


def hxb2_rt_edit(edit) -> str:
    genes = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))["genes"]
    return genes["PR"]["nucleotides"] + edit(genes["RT"]["nucleotides"])


def nt(codon: int) -> int:
    return (codon - 1) * 3


# patient_001 with RTG (M or V) at RT 184.
def patient_001_mixed(patient_001: str) -> str:
    at = 99 * 3 + nt(184)
    return patient_001[:at] + "RTG" + patient_001[at + 3:]


# Every field of AnalysisResponse, with the type types.ts gives it.
def assert_shape(r: dict) -> None:
    assert set(r) == {"schemaVersion", "sample", "ruleSet", "sequence", "mutations",
                      "drugs", "unsupportedDrugs", "modelScores", "warnings"}
    assert isinstance(r["schemaVersion"], str)

    s = r["sample"]
    assert set(s) == {"id", "lengthNt", "region", "codonRange", "ambiguousBases",
                      "alignmentMode", "ambiguityPolicy", "synthetic"}
    assert isinstance(s["id"], str) and isinstance(s["lengthNt"], int)
    assert s["region"] == "RT"
    assert isinstance(s["codonRange"], list) and len(s["codonRange"]) == 2
    assert all(isinstance(x, int) for x in s["codonRange"])
    assert isinstance(s["ambiguousBases"], int)
    assert s["alignmentMode"] in ("local", "semi-global")
    assert s["ambiguityPolicy"] in ("reject", "flag", "resolve")
    assert s["synthetic"] is False

    assert set(r["ruleSet"]) == {"name", "version", "provenance"}
    assert r["ruleSet"]["provenance"] == f"hivdb-{r['ruleSet']['version']}"

    seq = r["sequence"]
    assert set(seq) == {"nucleotides", "codonOffset"}
    assert isinstance(seq["nucleotides"], str) and len(seq["nucleotides"]) % 3 == 0
    assert seq["codonOffset"] == s["codonRange"][0]
    assert len(seq["nucleotides"]) // 3 == s["codonRange"][1] - s["codonRange"][0] + 1

    for m in r["mutations"]:
        assert set(m) == {"id", "gene", "position", "refAa", "altAa", "codon", "ntIndex"}
        assert m["gene"] == "RT"
        assert isinstance(m["position"], int) and isinstance(m["ntIndex"], int)
        assert len(m["refAa"]) == 1 and m["altAa"] and len(m["codon"]) == 3

    for d in r["drugs"]:
        assert set(d) == {"id", "name", "drugClass", "score", "level", "contributions"}
        assert d["drugClass"] in ("NRTI", "NNRTI")
        assert isinstance(d["score"], int) and d["level"] in LEVELS
        for c in d["contributions"]:
            assert set(c) == {"mutationId", "penalty"} and isinstance(c["penalty"], int)
        assert d["score"] == sum(c["penalty"] for c in d["contributions"])

    for u in r["unsupportedDrugs"]:
        assert set(u) == {"id", "name", "drugClass", "reason"}
    assert all(isinstance(w, str) for w in r["warnings"])


def test_patient_001(patient_001):
    r = analyze(fasta(patient_001, "patient_001"))
    assert_shape(r)
    assert [(m["id"], m["refAa"], m["altAa"], m["codon"]) for m in r["mutations"]] == [
        ("Y181C", "Y", "C", "TGT"), ("M184V", "M", "V", "GTG"),
    ]
    drugs = {d["id"]: (d["score"], d["level"]) for d in r["drugs"]}
    assert drugs["3TC"] == (60, "high")
    assert drugs["TDF"] == (-10, "susceptible")
    assert r["sample"]["codonRange"] == [1, 240] and r["sequence"]["codonOffset"] == 1
    assert r["ruleSet"] == {"name": "HIVDB", "version": "10.2", "provenance": "hivdb-10.2"}
    assert [u["id"] for u in r["unsupportedDrugs"]] == ["ABC", "AZT", "D4T", "DDI", "ISL", "DOR", "ETR", "RPV", "DPV"]


@pytest.mark.parametrize("accession", ACCEPTED)
def test_accepted_real_samples_have_the_full_shape(accession):
    r = analyze(file_text("stanford", f"{accession}.fasta"))
    assert_shape(r)
    assert r["sample"]["id"] == accession


def test_mixture_is_kept(patient_001):
    r = analyze(fasta(patient_001_mixed(patient_001)))
    m184 = next(m for m in r["mutations"] if m["position"] == 184)
    assert (m184["id"], m184["altAa"], m184["codon"]) == ("M184[M/V]", "V", "RTG")


def test_mixture_of_two_mutants_joins_alt_aas():
    r = analyze(file_text("stanford", "AF088087.fasta"))
    v35 = next(m for m in r["mutations"] if m["position"] == 35)
    assert (v35["id"], v35["altAa"]) == ("V35[I/M]", "I/M")


def test_frameshift_is_rejected():
    with pytest.raises(AnalysisError) as info:
        analyze(file_text("altered", "K03455_patient_001_frameshift.fasta"))
    assert info.value.code == "frameshift"
    assert str(info.value) == "Likely frameshift near RT position 119."


def test_bad_character_is_rejected():
    with pytest.raises(AnalysisError) as info:
        analyze(file_text("altered", "AF013426_digit.fasta"))
    assert info.value.code == "parse"
    assert str(info.value) == "Invalid character '7' at position 51."


def test_qc_coverage_failure_is_rejected():
    with pytest.raises(AnalysisError) as info:
        analyze(file_text("stanford", "AF169084.fasta"))
    assert info.value.code == "coverage"


def test_response_is_json_and_deterministic(patient_001):
    text = fasta(patient_001_mixed(patient_001))
    first = json.dumps(analyze(text), sort_keys=True)
    assert json.loads(first) == analyze(text)
    assert first == json.dumps(analyze(text), sort_keys=True)


def test_deletion_and_ambiguous_codon_become_warnings():
    r = analyze(fasta(hxb2_rt_edit(lambda rt: rt[:nt(67)] + rt[nt(68):nt(150)] + "NNN" + rt[nt(151):])))
    joined = " ".join(r["warnings"])
    assert "Deletion of RT 67 (67del), shown as ---." in joined
    assert "Codon at RT 150 (NNN) is too ambiguous to call; not scored." in joined
    assert r["sequence"]["nucleotides"][nt(67):nt(68)] == DELETED_CODON
    assert len(r["sequence"]["nucleotides"]) == 560 * 3


def test_insertion_becomes_a_warning_and_is_left_out_of_the_sequence():
    r = analyze(fasta(hxb2_rt_edit(lambda rt: rt[:nt(70)] + "AGT" + rt[nt(70):])))
    assert "Insertion after RT 69 (69_70insS), not in the mutation list." in r["warnings"]
    assert len(r["sequence"]["nucleotides"]) == 560 * 3  # the inserted codon is left out
    assert r["mutations"] == []


# The UI highlights nucleotides[ntIndex:ntIndex+3] for each mutation; it must be
# that mutation's codon, also after an insertion or a deletion upstream.
INDEL_SAMPLES = {
    "insertion after 69, M184V": lambda rt: rt[:nt(70)] + "AGT" + rt[nt(70):nt(184)] + "GTG" + rt[nt(185):],
    "deletion of 67, K103N, M184V": lambda rt: rt[:nt(67)] + rt[nt(68):nt(103)] + "AAC" + rt[nt(104):nt(184)] + "GTG" + rt[nt(185):],
}


def all_samples(patient_001):
    yield "patient_001", fasta(patient_001)
    yield "patient_001 mixed", fasta(patient_001_mixed(patient_001))
    for accession in ACCEPTED:
        yield accession, file_text("stanford", f"{accession}.fasta")
    for name, edit in INDEL_SAMPLES.items():
        yield name, fasta(hxb2_rt_edit(edit))


def test_every_mutation_codon_sits_at_its_nt_index(patient_001):
    checked = 0
    for name, text in all_samples(patient_001):
        r = analyze(text)
        nucleotides, offset = r["sequence"]["nucleotides"], r["sequence"]["codonOffset"]
        for m in r["mutations"]:
            assert nucleotides[m["ntIndex"]:m["ntIndex"] + 3] == m["codon"], (name, m["id"])
            assert m["ntIndex"] == (m["position"] - offset) * 3, (name, m["id"])
            checked += 1
        if name in INDEL_SAMPLES:
            assert any("RT 6" in w for w in r["warnings"])  # the indel was found
    assert checked > 100
