# Train our own scoring model: data/model.json and data/model_eval.json.
#
#     python -m scripts.train_model
#
# Data. Stanford's genotype-phenotype datasets (filtered, PhenoSense), one row
# per isolate: the measured fold change for each drug and CompMutList, the
# isolate's mutations relative to consensus B ('K65R, M184V, K103KN').
#     NRTI_DataSet.txt   3TC, TDF
#     NNRTI_DataSet.txt  EFV, NVP
# They are downloaded into data/training/ (git-ignored) when missing. A
# failed download stops the script.
#
# One model per drug:
#   rows       isolates with a measured fold above 0 for that drug
#   target     log10 of the fold
#   features   0/1, one per single-letter substitution ('M184V') carried by
#              at least MIN_COUNT training isolates; mixtures ('K103KN') and
#              indels are not features (counted on the training part only, so
#              the held-out part plays no role in choosing them)
#   split      80/20 random, seed 0
#   model      LassoCV(cv=5, random_state=0) on the training part
#   levels     four thresholds on the predicted log10 fold, chosen on the
#              training part to agree as often as possible with our HIVDB
#              scorer's levels for the same isolates (app/pipeline/score.py)
# FTC has no phenotype column of its own; it reuses the 3TC model, as HIVDB
# scores it the same as 3TC.
#
# model_eval.json is computed on the held-out 20% only. HIVDB's score is not
# a fold prediction, so its R² is that of a straight line from score to
# log10 fold, fitted on the training part.

from __future__ import annotations

import csv
import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
from rich.console import Console
from rich.table import Table
from scipy.stats import spearmanr
from sklearn.linear_model import LassoCV
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split

from app.pipeline.mutations import Mutation, MutationReport
from app.pipeline.score import score_drugs
from app.pipeline.score_model import LEVEL_ORDER, level_for
from app.rules import RuleSet, load_rules

DATA = Path(__file__).resolve().parent.parent / "data"
TRAINING = DATA / "training"
BASE_URL = "https://hivdb.stanford.edu/_wrapper/download/GenoPhenoDatasets/"
DATASETS = {"NRTI_DataSet.txt": ("3TC", "TDF"), "NNRTI_DataSet.txt": ("EFV", "NVP")}
SAME_AS = {"FTC": "3TC"}
# Output order, as in rules.json.
DRUG_ORDER = ("3TC", "FTC", "TDF", "EFV", "NVP")

VERSION = "lasso-1"
MIN_COUNT = 10
TEST_SIZE = 0.2
SEED = 0
# Folds are capped by the assay; isolates at or above this are 'stuck'.
FOLD_CAP = 100
# A threshold with no training isolate on one side of it sits this far (in
# log10 fold) past the last prediction on the other side.
EDGE = 1.0
DIGITS = 6

_SUBSTITUTION = re.compile(r"([A-Z])(\d+)([A-Z]+)")


@dataclass(frozen=True)
class Isolate:
    seq_id: str
    # Drug -> measured fold; drugs not measured are absent.
    folds: dict[str, float]
    # Substitutions and mixtures: (consensus residue, position, residues).
    # 'M184V' -> ('M', 184, 'V'), 'K103KN' -> ('K', 103, 'KN').
    # Indels and other tokens ('T69S_SA', 'K70~') are left out.
    changes: tuple[tuple[str, int, str], ...]


def read_dataset(path: Path, drugs: tuple[str, ...]) -> list[Isolate]:
    isolates = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            folds = {}
            for drug in drugs:
                value = row[drug].strip()
                if value not in ("", "NA") and float(value) > 0:
                    folds[drug] = float(value)
            changes = []
            for token in (row.get("CompMutList") or "").split(","):
                match = _SUBSTITUTION.fullmatch(token.strip())
                if match:
                    changes.append((match.group(1), int(match.group(2)), match.group(3)))
            isolates.append(Isolate(row["SeqID"], folds, tuple(changes)))
    return isolates


# The isolate as a MutationReport, so the HIVDB scorer can read it. Only the
# fields score_drugs uses carry meaning.
def as_report(isolate: Isolate) -> MutationReport:
    mutations = tuple(
        Mutation(position, ref, tuple(sorted(set(residues))), f"{ref}{position}{residues}", 0, 0, "")
        for ref, position, residues in isolate.changes
    )
    return MutationReport(mutations, (), ())


# (position, residue) of each single-letter substitution; mixtures excluded.
def substitutions(isolate: Isolate) -> set[tuple[int, str]]:
    return {(position, residues) for _, position, residues in isolate.changes if len(residues) == 1}


# Four thresholds on `predictions` that make level_for agree with `levels`
# (indexes into LEVEL_ORDER) as often as possible. Levels must rise with the
# prediction, so this is a best monotone labelling of the sorted predictions,
# found exactly by dynamic programming over groups of tied predictions.
def fit_thresholds(predictions: np.ndarray, levels: np.ndarray) -> list[float]:
    values = np.unique(predictions)
    counts = np.zeros((len(values), len(LEVEL_ORDER)), dtype=int)
    np.add.at(counts, (np.searchsorted(values, predictions), levels), 1)

    # best[g, k]: most matches for groups 0..g with group g labelled k.
    best = np.zeros_like(counts, dtype=float)
    choice = np.zeros_like(counts)
    best[0] = counts[0]
    for g in range(1, len(values)):
        for k in range(len(LEVEL_ORDER)):
            prev = int(np.argmax(best[g - 1, : k + 1]))
            choice[g, k] = prev
            best[g, k] = best[g - 1, prev] + counts[g, k]
    labels = [int(np.argmax(best[-1]))]
    for g in range(len(values) - 1, 0, -1):
        labels.append(int(choice[g, labels[-1]]))
    labels.reverse()

    thresholds = []
    for k in range(1, len(LEVEL_ORDER)):
        below = [v for v, label in zip(values, labels) if label < k]
        above = [v for v, label in zip(values, labels) if label >= k]
        if below and above:
            thresholds.append((below[-1] + above[0]) / 2)
        elif above:
            thresholds.append(above[0] - EDGE)
        else:
            thresholds.append(below[-1] + EDGE)
    return [round(float(t), DIGITS) for t in thresholds]


def _level_index(log10_fold: float, thresholds: list[float]) -> int:
    return LEVEL_ORDER.index(level_for(log10_fold, tuple(thresholds)))


def train_drug(isolates: list[Isolate], drug: str, rules: RuleSet, min_count: int = MIN_COUNT) -> tuple[dict, dict]:
    rows = [i for i in isolates if drug in i.folds]
    train, test = train_test_split(rows, test_size=TEST_SIZE, random_state=SEED)

    seen: dict[tuple[int, str], int] = {}
    for isolate in train:
        for feature in substitutions(isolate):
            seen[feature] = seen.get(feature, 0) + 1
    features = sorted(f for f, n in seen.items() if n >= min_count)
    # The consensus residue for each feature's name ('M184V').
    ref_at = {position: ref for isolate in rows for ref, position, _ in isolate.changes}

    def matrix(part: list[Isolate]) -> np.ndarray:
        return np.array([[f in substitutions(i) for f in features] for i in part], dtype=float)

    def target(part: list[Isolate]) -> np.ndarray:
        return np.log10([i.folds[drug] for i in part])

    def hivdb(part: list[Isolate]) -> tuple[np.ndarray, np.ndarray]:
        scores = [next(d for d in score_drugs(as_report(i), rules) if d.id == drug) for i in part]
        return np.array([d.score for d in scores]), np.array([LEVEL_ORDER.index(d.level) for d in scores])

    x_train, y_train, x_test, y_test = matrix(train), target(train), matrix(test), target(test)
    lasso = LassoCV(cv=5, random_state=SEED).fit(x_train, y_train)

    # Round first, then evaluate the model exactly as it is saved.
    intercept = round(float(lasso.intercept_), DIGITS)
    coef = np.round(lasso.coef_, DIGITS)
    weights = {f"{ref_at[p]}{p}{aa}": float(w) for (p, aa), w in zip(features, coef) if w != 0}
    pred_train = x_train @ coef + intercept
    pred_test = x_test @ coef + intercept

    score_train, level_train = hivdb(train)
    score_test, level_test = hivdb(test)
    thresholds = fit_thresholds(pred_train, level_train)

    ours = np.array([_level_index(p, thresholds) for p in pred_test])
    confusion = np.zeros((len(LEVEL_ORDER), len(LEVEL_ORDER)), dtype=int)
    np.add.at(confusion, (level_test, ours), 1)
    slope, offset = np.polyfit(score_train, y_train, 1)

    model = {
        "id": drug,
        "intercept": intercept,
        "weights": dict(sorted(weights.items(), key=lambda kv: (int(kv[0][1:-1]), kv[0][-1]))),
        "thresholds": thresholds,
        "alpha": float(lasso.alpha_),
        "counts": {
            "rows": len(rows),
            "features": len(features),
            "nonZero": len(weights),
            "train": len(train),
            "test": len(test),
        },
    }
    evaluation = {
        "id": drug,
        "test": len(test),
        "spearman": {
            "ours": round(float(spearmanr(pred_test, y_test).statistic), 4),
            "hivdb": round(float(spearmanr(score_test, y_test).statistic), 4),
        },
        "r2": {
            "ours": round(float(r2_score(y_test, pred_test)), 4),
            "hivdb": round(float(r2_score(y_test, slope * score_test + offset)), 4),
        },
        "levelAgreement": {
            "exact": round(float(np.mean(ours == level_test)), 4),
            "withinOne": round(float(np.mean(np.abs(ours - level_test) <= 1)), 4),
        },
        "confusion": {"rows": "hivdb", "columns": "ours", "levels": list(LEVEL_ORDER), "counts": confusion.tolist()},
        "atFoldCap": round(float(np.mean(10 ** y_test >= FOLD_CAP)), 4),
    }
    return model, evaluation


def build(paths: dict[str, Path], rules: RuleSet, trained: str, min_count: int = MIN_COUNT) -> tuple[dict, dict]:
    models, evaluations = {}, {}
    for name, drugs in DATASETS.items():
        isolates = read_dataset(paths[name], drugs)
        for drug in drugs:
            models[drug], evaluations[drug] = train_drug(isolates, drug, rules, min_count)
    for drug, source in SAME_AS.items():
        models[drug] = evaluations[drug] = {"id": drug, "sameAs": source}
    header = {"version": VERSION, "trained": trained}
    return (
        {**header, "drugs": [models[d] for d in DRUG_ORDER]},
        {**header, "split": f"{TEST_SIZE:.0%} held out, seed {SEED}", "drugs": [evaluations[d] for d in DRUG_ORDER]},
    )


def download(name: str) -> Path:
    path = TRAINING / name
    if not path.exists():
        TRAINING.mkdir(parents=True, exist_ok=True)
        try:
            with urllib.request.urlopen(BASE_URL + name, timeout=60) as response:
                path.write_bytes(response.read())
        except OSError as err:
            sys.exit(f"Could not download {BASE_URL + name}: {err}")
    return path


def summary(evaluation: dict) -> Table:
    table = Table(title="Own model vs HIVDB, held-out 20%")
    for column in ("Drug", "Test", "Spearman ours", "Spearman HIVDB", "Exact level", "Within one"):
        table.add_column(column, justify="left" if column == "Drug" else "right")
    for e in evaluation["drugs"]:
        if "sameAs" in e:
            table.add_row(e["id"], f"= {e['sameAs']}", "", "", "", "")
            continue
        table.add_row(
            e["id"], str(e["test"]),
            f"{e['spearman']['ours']:.3f}", f"{e['spearman']['hivdb']:.3f}",
            f"{e['levelAgreement']['exact']:.1%}", f"{e['levelAgreement']['withinOne']:.1%}",
        )
    return table


def main() -> None:
    paths = {name: download(name) for name in DATASETS}
    model, evaluation = build(paths, load_rules(), date.today().isoformat())
    (DATA / "model.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    (DATA / "model_eval.json").write_text(json.dumps(evaluation, indent=2) + "\n", encoding="utf-8")
    Console().print(summary(evaluation))


if __name__ == "__main__":
    main()
