# Loads the HIVDB scoring rules built by scripts/build_rules.py.
# Kept outside app.pipeline because it reads a file; the scoring step takes a
# RuleSet as an argument and stays pure.
#
# A drug's rules are a list of terms. A term is a list of entries, and scores
# the largest penalty among its entries that apply (HIVDB's MAX(...) groups);
# a plain HIVDB term is a list of one entry. An entry applies when all of its
# conditions hold (HIVDB's AND).
#
# A condition is written as in HIVDB: '184V' or '65RN' (position, then any of
# the listed amino acids), '69i' (insertion) or '67d' (deletion).

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "rules.json"

INSERTION, DELETION = "i", "d"
_CONDITION = re.compile(r"(\d+)([A-Z]+|i|d)")


@dataclass(frozen=True)
class Condition:
    position: int
    # Amino acids that satisfy it; empty for an insertion or deletion.
    aas: frozenset[str]
    # None, INSERTION or DELETION.
    indel: str | None

    # Whether a residue satisfies it. Indel conditions are checked by the
    # scorer against the sample's indels, never against a residue.
    def holds(self, aa: str | None) -> bool:
        return self.indel is None and aa in self.aas


@dataclass(frozen=True)
class Entry:
    conditions: tuple[Condition, ...]
    score: int


@dataclass(frozen=True)
class Drug:
    id: str
    name: str
    drug_class: str
    terms: tuple[tuple[Entry, ...], ...]


@dataclass(frozen=True)
class UnscoredDrug:
    id: str
    name: str
    drug_class: str


@dataclass(frozen=True)
class RuleSet:
    name: str
    version: str
    date: str
    drugs: tuple[Drug, ...]
    # RT drugs HIVDB scores that this rule set leaves out.
    unscored: tuple[UnscoredDrug, ...] = ()


# '65RN' -> Condition(65, {'R', 'N'}, None); raises ValueError on anything else.
def parse_condition(text: str) -> Condition:
    match = _CONDITION.fullmatch(text)
    if not match:
        raise ValueError(f"Not a rule condition: {text!r}.")
    position, what = int(match.group(1)), match.group(2)
    if what in (INSERTION, DELETION):
        return Condition(position, frozenset(), what)
    return Condition(position, frozenset(what), None)


def _terms(raw: list) -> tuple[tuple[Entry, ...], ...]:
    return tuple(
        tuple(Entry(tuple(parse_condition(c) for c in e["when"]), e["score"]) for e in term)
        for term in raw
    )


@lru_cache(maxsize=None)
def load_rules(path: Path = DEFAULT_PATH) -> RuleSet:
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = {d["id"]: d for d in data["drugs"]}
    drugs = tuple(
        Drug(d["id"], d["name"], d["drugClass"], _terms(raw[d.get("sameAs", d["id"])]["terms"]))
        for d in data["drugs"]
    )
    unscored = tuple(UnscoredDrug(d["id"], d["name"], d["drugClass"]) for d in data.get("unscoredDrugs", ()))
    return RuleSet(data["name"], data["version"], data["date"], drugs, unscored)
