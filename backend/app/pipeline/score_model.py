# Step 6b: score each drug with our own model, next to the HIVDB rules.
#
# The model (app/model.py, trained by scripts/train_model.py on Stanford's
# genotype-phenotype data) predicts log10 of the fold change in
# susceptibility: intercept plus the weights of the mutations present. Four
# thresholds on that prediction give the same five levels as HIVDB.
#
# Same conventions as the HIVDB scorer (score.py):
#   - a mixture is read as its mutant options (wildtype and stop dropped), and
#     the option with the largest weight is used
#   - a mutation the model has no weight for counts 0
#   - indels and ambiguous codons are ignored (only MutationReport.mutations
#     is read)

from __future__ import annotations

from dataclasses import dataclass

from app.model import DrugModel, ModelSet
from app.pipeline.mutations import MutationReport
from app.pipeline.translate import STOP

# Lowest to highest; level i covers predictions from threshold i-1 to threshold i.
LEVEL_ORDER = ("susceptible", "potential-low", "low", "intermediate", "high")


@dataclass(frozen=True)
class ModelScore:
    id: str
    log10_fold: float
    fold: float
    level: str


def level_for(log10_fold: float, thresholds: tuple[float, ...]) -> str:
    return LEVEL_ORDER[sum(log10_fold >= t for t in thresholds)]


def _predict(drug: DrugModel, report: MutationReport) -> float:
    total = drug.intercept
    for m in report.mutations:
        options = [aa for aa in m.observed if aa not in (STOP, m.ref_aa)]
        if options:
            total += max(drug.weights.get((m.position, aa), 0.0) for aa in options)
    return total


def score_model(report: MutationReport, model: ModelSet) -> tuple[ModelScore, ...]:
    scores = []
    for drug in model.drugs:
        log10_fold = _predict(drug, report)
        scores.append(ModelScore(drug.id, log10_fold, 10 ** log10_fold, level_for(log10_fold, drug.thresholds)))
    return tuple(scores)
