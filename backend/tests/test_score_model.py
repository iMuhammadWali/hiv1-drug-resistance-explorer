# Step 6b: our own model. Uses the saved data/model.json; no network.

import json

from fastapi.testclient import TestClient

from app.main import MODEL_EVAL, app as api
from app.model import DEFAULT_PATH as MODEL_PATH, DrugModel, ModelSet, load_model
from app.pipeline.analyze import analyze
from app.pipeline.mutations import AmbiguousCodon, Indel, MutationReport
from app.pipeline.score_model import LEVEL_ORDER, level_for, score_model
from tests.conftest import SAMPLES
from tests.test_score import report

DRUGS = ["3TC", "FTC", "TDF", "EFV", "NVP"]


def levels(*notations: str) -> dict[str, str]:
    return {s.id: s.level for s in score_model(report(*notations), load_model())}


# A one-drug model with the given weights; thresholds 0.1, 0.2, 0.3, 0.4.
def toy(weights: dict[tuple[int, str], float]) -> ModelSet:
    return ModelSet("toy", "2026-01-01", (DrugModel("X", 0.0, weights, (0.1, 0.2, 0.3, 0.4)),))


def test_model_covers_the_five_drugs_in_order():
    assert [d.id for d in load_model().drugs] == DRUGS


def test_model_files_load_and_name_every_drug():
    model = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    evaluation = json.loads(MODEL_EVAL.read_text(encoding="utf-8"))
    assert [d["id"] for d in model["drugs"]] == DRUGS
    assert [d["id"] for d in evaluation["drugs"]] == DRUGS
    for d in model["drugs"]:
        if "sameAs" in d:
            continue
        assert len(d["thresholds"]) == 4 and d["thresholds"] == sorted(d["thresholds"])
        assert d["counts"]["nonZero"] == len(d["weights"])
        assert d["counts"]["train"] + d["counts"]["test"] == d["counts"]["rows"]
    for e in evaluation["drugs"]:
        if "sameAs" in e:
            continue
        counts = e["confusion"]["counts"]
        assert len(counts) == 5 and all(len(row) == 5 for row in counts)
        assert sum(map(sum, counts)) == e["test"]


def test_k103n_alone_is_high_for_efv_and_nvp_only():
    got = levels("K103N")
    assert got["EFV"] == got["NVP"] == "high"
    assert all(got[d] != "high" for d in ("3TC", "FTC", "TDF"))


def test_m184v_alone_is_high_for_3tc_and_ftc():
    got = levels("M184V")
    assert got["3TC"] == got["FTC"] == "high"


def test_ftc_always_equals_3tc():
    for notations in [(), ("M184V",), ("K65R",), ("M184[M/V]",), ("M41L", "T215Y"), ("K103N", "Y181C")]:
        scores = {s.id: s for s in score_model(report(*notations), load_model())}
        assert (scores["FTC"].log10_fold, scores["FTC"].level) == (scores["3TC"].log10_fold, scores["3TC"].level)


def test_prediction_is_intercept_plus_weights():
    [s] = score_model(report("K65R", "M184V"), toy({(65, "R"): 0.15, (184, "V"): 0.1}))
    assert abs(s.log10_fold - 0.25) < 1e-12
    assert abs(s.fold - 10 ** 0.25) < 1e-12
    assert s.level == "low"


def test_mixture_uses_its_largest_mutant_weight():
    model = toy({(184, "V"): 0.35, (184, "I"): 0.05, (184, "M"): 9.0})
    [s] = score_model(report("M184[I/V]"), model)
    assert s.log10_fold == 0.35
    # The wildtype in a mixture is dropped, whatever its weight.
    [s] = score_model(report("M184[M/V]"), model)
    assert s.log10_fold == 0.35


def test_mutation_without_a_weight_counts_zero():
    [s] = score_model(report("A3C"), toy({(184, "V"): 0.35}))
    assert s.log10_fold == 0.0 and s.level == "susceptible"


def test_indels_and_ambiguous_codons_are_ignored():
    indels = (Indel(69, "insertion", "69_70insS", (("S",),), 1, 0), Indel(67, "deletion", "67del", (), None, None))
    ambiguous = (AmbiguousCodon(184, "M", "NNN", 1, 0),)
    [s] = score_model(MutationReport((), indels, ambiguous), toy({(69, "S"): 1.0, (184, "V"): 1.0}))
    assert s.log10_fold == 0.0


def test_levels_follow_the_thresholds():
    thresholds = (0.1, 0.2, 0.3, 0.4)
    assert [level_for(x, thresholds) for x in (0.0, 0.1, 0.25, 0.3, 2.0)] == [
        "susceptible", "potential-low", "low", "intermediate", "high",
    ]
    assert LEVEL_ORDER == ("susceptible", "potential-low", "low", "intermediate", "high")


def test_patient_001_has_model_scores_for_the_five_drugs():
    text = SAMPLES.joinpath("altered", "K03455_patient_001.fasta").read_text(encoding="utf-8")
    scores = analyze(text)["modelScores"]
    assert [s["id"] for s in scores] == DRUGS
    for s in scores:
        assert set(s) == {"id", "predictedFold", "level"}
        assert s["predictedFold"] > 0 and s["level"] in LEVEL_ORDER
    by_id = {s["id"]: s for s in scores}
    # Y181C and M184V.
    assert by_id["3TC"]["level"] == "high" and by_id["NVP"]["level"] == "high"
    assert by_id["FTC"] == {**by_id["3TC"], "id": "FTC"}


def test_model_eval_endpoint_returns_the_saved_file():
    response = TestClient(api).get("/model-eval")
    assert response.status_code == 200
    assert response.json() == json.loads(MODEL_EVAL.read_text(encoding="utf-8"))
