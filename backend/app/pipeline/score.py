# Step 6: score each drug from the called mutations, the HIVDB way.
#
# A drug's score is the sum of its rule terms (see app/rules.py): single
# mutation penalties and combination penalties alike. Scores can be negative.
# A mutation no rule mentions scores 0. Indels and ambiguous codons are not
# scored: only MutationReport.mutations is read.
#
# Mixtures, as HIVDB documents them: "When there is a mixture of two
# mutations at the same position, the mutation associated with the largest
# penalty is scored. Therefore, if a mutation associated with a negative
# penalty score is present in a mixture with the wildtype amino acid at that
# position, there will be no negative penalty score."
# So every way of reading the mixtures is tried, the wildtype (or any residue
# no rule names) counting 0, and each term keeps its largest value.
# A stop option inside a mixture is ignored.
#
# Levels follow HIVDB's global range: below 10 susceptible, 10-14 potential
# low-level, 15-29 low-level, 30-59 intermediate, 60 and above high-level.

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from app.pipeline.mutations import MutationReport
from app.pipeline.translate import STOP
from app.rules import Drug, Entry, RuleSet

# (minimum score, level), highest first; below the last minimum: SUSCEPTIBLE.
LEVELS = ((60, "high"), (30, "intermediate"), (15, "low"), (10, "potential-low"))
SUSCEPTIBLE = "susceptible"


@dataclass(frozen=True)
class Contribution:
    # Sample notation of the scored mutation, or several joined by ' + '
    # for a combination penalty: 'M184V', 'M41L + T215Y'.
    mutation_id: str
    penalty: int


@dataclass(frozen=True)
class DrugScore:
    id: str
    name: str
    drug_class: str
    score: int
    level: str
    # Every term that added a non-zero penalty, in rule order.
    contributions: tuple[Contribution, ...]


def level_for(score: int) -> str:
    for minimum, level in LEVELS:
        if score >= minimum:
            return level
    return SUSCEPTIBLE


# The term's largest value over every reading of the mixtures it touches,
# and the entry that gave it (None when nothing applies).
def _score_term(
    term: tuple[Entry, ...], options: dict[int, tuple[str | None, ...]],
) -> tuple[int, Entry | None]:
    positions = sorted({c.position for entry in term for c in entry.conditions})
    best: tuple[int, Entry | None] | None = None
    for reading in product(*(options.get(p, (None,)) for p in positions)):
        aa_at = dict(zip(positions, reading))
        applies = [e for e in term if all(c.holds(aa_at[c.position]) for c in e.conditions)]
        value = max(((e.score, e) for e in applies), key=lambda v: v[0], default=(0, None))
        if best is None or value[0] > best[0]:
            best = value
    return best if best is not None else (0, None)


def _score_drug(drug: Drug, options: dict[int, tuple[str | None, ...]], notations: dict[int, str]) -> DrugScore:
    contributions: list[Contribution] = []
    for term in drug.terms:
        value, entry = _score_term(term, options)
        if entry is not None and value != 0:
            positions = dict.fromkeys(c.position for c in entry.conditions)
            contributions.append(Contribution(" + ".join(notations[p] for p in positions), value))
    score = sum(c.penalty for c in contributions)
    return DrugScore(drug.id, drug.name, drug.drug_class, score, level_for(score), tuple(contributions))


def score_drugs(report: MutationReport, rules: RuleSet) -> tuple[DrugScore, ...]:
    # Amino acids each mutated position may carry; the wildtype stays in a
    # mixture as an option that no rule names. Unmutated positions are absent.
    options: dict[int, tuple[str | None, ...]] = {}
    notations: dict[int, str] = {}
    for m in report.mutations:
        aas = tuple(aa for aa in m.observed if aa != STOP)
        if aas:
            options[m.position] = aas
            notations[m.position] = m.notation
    return tuple(_score_drug(drug, options, notations) for drug in rules.drugs)
