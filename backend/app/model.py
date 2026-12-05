# Loads our own scoring model, built by scripts/train_model.py.
# Kept outside app.pipeline because it reads a file; the model scoring step
# takes a ModelSet as an argument and stays pure.
#
# One linear model per drug, predicting log10 of the fold change in
# susceptibility from 0/1 mutation features:
#     log10 fold = intercept + sum of the weights of the mutations present
# and four thresholds on that prediction that split it into the five levels.
#
# Weights are keyed by notation in the file ('M184V') and by (position, amino
# acid) here, since the training data names the consensus B residue and our
# mutations name the HXB2 one; the mutant residue is what counts.

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "model.json"

_NOTATION = re.compile(r"[A-Z](\d+)([A-Z])")


@dataclass(frozen=True)
class DrugModel:
    id: str
    intercept: float
    # (RT position, mutant amino acid) -> weight on log10 fold.
    weights: dict[tuple[int, str], float]
    # Four increasing cut points on the predicted log10 fold.
    thresholds: tuple[float, float, float, float]


@dataclass(frozen=True)
class ModelSet:
    version: str
    trained: str
    drugs: tuple[DrugModel, ...]


def _weights(raw: dict[str, float]) -> dict[tuple[int, str], float]:
    weights: dict[tuple[int, str], float] = {}
    for notation, weight in raw.items():
        match = _NOTATION.fullmatch(notation)
        if not match:
            raise ValueError(f"Not a model feature: {notation!r}.")
        weights[(int(match.group(1)), match.group(2))] = weight
    return weights


@lru_cache(maxsize=None)
def load_model(path: Path = DEFAULT_PATH) -> ModelSet:
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = {d["id"]: d for d in data["drugs"]}
    drugs = []
    for d in data["drugs"]:
        source = raw[d.get("sameAs", d["id"])]
        drugs.append(DrugModel(
            d["id"], source["intercept"], _weights(source["weights"]), tuple(source["thresholds"]),
        ))
    return ModelSet(data["version"], data["trained"], tuple(drugs))
