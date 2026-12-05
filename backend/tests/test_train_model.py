# scripts/train_model.py on a small made-up dataset in Stanford's layout.
# No network, and data/model.json is not touched.

import json

import numpy as np

from app.model import load_model
from app.pipeline.score_model import score_model
from app.rules import load_rules
from scripts.train_model import DATASETS, build, fit_thresholds, read_dataset
from tests.test_score import report

ROWS = 100


# Every other isolate carries the class's key mutation and a high fold; a few
# odd tokens and missing folds show up along the way.
def fake_dataset(path, drugs, mutation, folds):
    lines = ["SeqID\t" + "\t".join(drugs) + "\tCompMutList"]
    for i in range(ROWS):
        spread = 1 + (i % 5) / 10
        if i % 2 == 0:
            values = [f * spread for f in folds]
            tokens = f"{mutation}, K103KN, T69S_SA, K70~"
        else:
            values = [spread] * len(drugs)
            tokens = "NULL" if i % 7 == 0 else "V35T"
        cells = ["NA" if i % 13 == 0 and j == 0 else f"{v:.2f}" for j, v in enumerate(values)]
        lines.append(f"{i}\t" + "\t".join(cells) + f"\t{tokens}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def train(tmp_path):
    paths = {}
    for (name, drugs), (mutation, folds) in zip(DATASETS.items(), [("M184V", (80, 0.5)), ("K103N", (40, 90))]):
        paths[name] = tmp_path / name
        fake_dataset(paths[name], drugs, mutation, folds)
    return paths, build(paths, load_rules(), "2026-01-01")


def test_read_dataset_keeps_substitutions_and_mixtures_only(tmp_path):
    paths, _ = train(tmp_path)
    isolates = read_dataset(paths["NRTI_DataSet.txt"], ("3TC", "TDF"))
    assert len(isolates) == ROWS
    assert isolates[2].changes == (("M", 184, "V"), ("K", 103, "KN"))
    # 'NA' is not a measurement.
    assert "3TC" not in isolates[0].folds and "TDF" in isolates[0].folds


def test_training_on_a_fake_dataset(tmp_path):
    _, (model, evaluation) = train(tmp_path)
    assert [d["id"] for d in model["drugs"]] == ["3TC", "FTC", "TDF", "EFV", "NVP"]
    assert model["drugs"][1] == {"id": "FTC", "sameAs": "3TC"}
    by_id = {d["id"]: d for d in model["drugs"]}

    # Mixtures and indels are never features.
    for d in by_id.values():
        assert all("KN" not in name and "_" not in name for name in d.get("weights", {}))
    assert by_id["3TC"]["weights"]["M184V"] > 1
    assert by_id["TDF"]["weights"]["M184V"] < 0
    assert by_id["EFV"]["weights"]["K103N"] > 1
    assert by_id["3TC"]["counts"]["rows"] == ROWS - len(range(0, ROWS, 13))

    for e in evaluation["drugs"]:
        if "sameAs" not in e:
            assert sum(map(sum, e["confusion"]["counts"])) == e["test"]
            assert 0 <= e["levelAgreement"]["exact"] <= e["levelAgreement"]["withinOne"] <= 1

    path = tmp_path / "model.json"
    path.write_text(json.dumps(model), encoding="utf-8")
    scores = {s.id: s.level for s in score_model(report("M184V"), load_model(path))}
    assert scores["3TC"] == scores["FTC"] == "high"


def test_thresholds_follow_the_reference_levels():
    predictions = np.array([0.0, 0.1, 0.5, 0.6, 1.0, 1.2, 2.0, 2.5])
    levels = np.array([0, 0, 1, 1, 2, 3, 4, 4])
    assert fit_thresholds(predictions, levels) == [0.3, 0.8, 1.1, 1.6]
