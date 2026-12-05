# Step 6: score each drug from the called mutations, the HIVDB way.
#
# A drug's score is the sum of its rule terms (see app/rules.py): single
# mutation penalties and combination penalties alike. Scores can be negative.
# A mutation no rule mentions scores 0. Insertions and deletions are scored
# by HIVDB's indel rules ('69i', '67d'); ambiguous codons are not scored.
#
# Mixtures. HIVDB's documentation says: "if a mutation associated with a
# negative penalty score is present in a mixture with the wildtype amino acid
# at that position, there will be no negative penalty score." Stanford's
# engine does not do that: it drops the wildtype from a mixture and scores the
# mutant options, so M184[M/V] gives TDF -10, the same as M184V (checked on
# hivdb.stanford.edu/graphql with an RTG codon at RT 184). The documentation
# and the engine disagree; we follow the engine.
# So the wildtype and any stop option are removed, every reading of the
# remaining mutant options is tried, and each term keeps its largest value
# (a mutant option no rule names counts 0).
#
# Levels follow HIVDB's global range: below 10 susceptible, 10-14 potential
# low-level, 15-29 low-level, 30-59 intermediate, 60 and above high-level.

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from app.pipeline.mutations import MutationReport
from app.pipeline.translate import STOP
from app.rules import DELETION, INSERTION, Condition, Drug, Entry, RuleSet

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


# What the sample carries, as the rules see it.
@dataclass(frozen=True)
class _Sample:
    # Mutant amino acids each position may carry; unmutated positions are absent.
    options: dict[int, tuple[str, ...]]
    # (position, INSERTION or DELETION) for every indel.
    indels: frozenset[tuple[int, str]]
    # Contribution name of each condition: 'M184V', 'K103[K/N]', '69ins', '67del'.
    names: dict[tuple[int, str | None], str]

    def holds(self, c: Condition, aa: str | None) -> bool:
        return (c.position, c.indel) in self.indels if c.indel else c.holds(aa)

    def name(self, c: Condition) -> str:
        return self.names[(c.position, c.indel)]


# The term's largest value over every reading of the mixtures it touches,
# and the entry that gave it (None when nothing applies).
def _score_term(term: tuple[Entry, ...], sample: _Sample) -> tuple[int, Entry | None]:
    positions = sorted({c.position for entry in term for c in entry.conditions if not c.indel})
    best: tuple[int, Entry | None] | None = None
    for reading in product(*(sample.options.get(p, (None,)) for p in positions)):
        aa_at = dict(zip(positions, reading))
        applies = [e for e in term if all(sample.holds(c, aa_at.get(c.position)) for c in e.conditions)]
        value = max(((e.score, e) for e in applies), key=lambda v: v[0], default=(0, None))
        if best is None or value[0] > best[0]:
            best = value
    return best if best is not None else (0, None)


def _score_drug(drug: Drug, sample: _Sample) -> DrugScore:
    contributions: list[Contribution] = []
    for term in drug.terms:
        value, entry = _score_term(term, sample)
        if entry is not None and value != 0:
            names = dict.fromkeys(sample.name(c) for c in entry.conditions)
            contributions.append(Contribution(" + ".join(names), value))
    score = sum(c.penalty for c in contributions)
    return DrugScore(drug.id, drug.name, drug.drug_class, score, level_for(score), tuple(contributions))


def score_drugs(report: MutationReport, rules: RuleSet) -> tuple[DrugScore, ...]:
    options: dict[int, tuple[str, ...]] = {}
    names: dict[tuple[int, str | None], str] = {}
    for m in report.mutations:
        aas = tuple(aa for aa in m.observed if aa not in (STOP, m.ref_aa))
        if aas:
            options[m.position] = aas
            names[(m.position, None)] = m.notation
    indels = set()
    for indel in report.indels:
        kind = INSERTION if indel.kind == "insertion" else DELETION
        indels.add((indel.position, kind))
        names[(indel.position, kind)] = f"{indel.position}{'ins' if kind == INSERTION else 'del'}"
    sample = _Sample(options, frozenset(indels), names)
    return tuple(_score_drug(drug, sample) for drug in rules.drugs)
