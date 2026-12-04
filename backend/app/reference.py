# Loads the HXB2 reference built by scripts/build_reference.py.
# Kept outside app.pipeline because it reads a file; pipeline modules take a
# Reference as an argument and stay pure.

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "reference.json"


@dataclass(frozen=True)
class Reference:
    name: str
    accession: str
    # Protease and reverse transcriptase proteins, one letter per residue.
    pr: str
    rt: str

    # PR followed by RT: the sequence the input is aligned against.
    @property
    def protein(self) -> str:
        return self.pr + self.rt


@lru_cache(maxsize=None)
def load_reference(path: Path = DEFAULT_PATH) -> Reference:
    data = json.loads(path.read_text(encoding="utf-8"))
    genes = data["genes"]
    return Reference(
        name=data["name"],
        accession=data["accession"],
        pr=genes["PR"]["protein"],
        rt=genes["RT"]["protein"],
    )
