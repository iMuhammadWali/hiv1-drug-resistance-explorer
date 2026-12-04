# Step 2: translate nucleotides to amino acids.
#
# Input is a validated sequence (ACGT plus IUPAC mixed bases). The whole
# sequence is translated in its best reading frame: the one with the fewest
# certain stop codons, frame 0 winning ties. Every amino acid keeps the index
# of the codon it came from.
#
# Indels are not handled here. A frameshift mid-sequence will show up as stop
# codons after it; detecting that is the QC step's job, after alignment.
#
# A codon with a mixed base can code for more than one amino acid. Every
# possibility is kept, e.g. RTG -> ('M', 'V'). Choosing how to report a
# mixture belongs to the mutation step, so nothing is collapsed here.
# If every expansion gives the same amino acid (CTN -> 'L') there is one option.

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

# Standard genetic code, codons in TCAG order: TTT, TTC, TTA, TTG, TCT, ...
_BASES = "TCAG"
_AAS = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
CODON_TABLE: dict[str, str] = {
    "".join(codon): aa for codon, aa in zip(product(_BASES, repeat=3), _AAS)
}

STOP = "*"

# IUPAC nucleotide codes and the plain bases each one stands for.
IUPAC: dict[str, str] = {
    "A": "A", "C": "C", "G": "G", "T": "T",
    "R": "AG", "Y": "CT", "S": "CG", "W": "AT", "K": "GT", "M": "AC",
    "B": "CGT", "D": "AGT", "H": "ACT", "V": "ACG",
    "N": "ACGT",
}


# Every amino acid a codon can code for, sorted. 'RTG' -> ('M', 'V').
@lru_cache(maxsize=None)
def translate_codon(codon: str) -> tuple[str, ...]:
    codon = codon.upper()
    if len(codon) != 3:
        raise ValueError(f"A codon has 3 bases, got {codon!r}.")
    try:
        choices = [IUPAC[base] for base in codon]
    except KeyError as err:
        raise ValueError(f"Not a nucleotide code: {err.args[0]!r}.") from None
    return tuple(sorted({CODON_TABLE["".join(c)] for c in product(*choices)}))


@dataclass(frozen=True)
class Codon:
    # 1-based codon number within the input (not an RT position yet).
    number: int
    # 0-based offset of the codon's first base in the input sequence.
    nt_index: int
    bases: str
    # Every amino acid this codon can code for; more than one for a mixture.
    aas: tuple[str, ...]

    @property
    def has_mixed_base(self) -> bool:
        return any(base not in "ACGT" for base in self.bases)

    @property
    def is_mixture(self) -> bool:
        return len(self.aas) > 1

    # One letter for display: the amino acid, or X when it is a mixture.
    @property
    def letter(self) -> str:
        return self.aas[0] if len(self.aas) == 1 else "X"


@dataclass(frozen=True)
class Translation:
    # The reading frame that was chosen: 0, 1 or 2 bases skipped at the start.
    frame: int
    codons: tuple[Codon, ...]
    # Bases before the frame starts, and bases after the last full codon.
    leading: str
    trailing: str
    # Certain stop codons in frames 0, 1 and 2; the chosen frame has the fewest.
    stops_per_frame: tuple[int, int, int]

    # One letter per codon, X for mixtures. For display only.
    @property
    def protein(self) -> str:
        return "".join(codon.letter for codon in self.codons)

    # Codon numbers that are a stop for certain (not stop-or-something).
    @property
    def stops(self) -> tuple[int, ...]:
        return tuple(c.number for c in self.codons if c.aas == (STOP,))

    @property
    def mixtures(self) -> tuple[Codon, ...]:
        return tuple(c for c in self.codons if c.is_mixture)


def _codons(sequence: str, frame: int) -> tuple[Codon, ...]:
    end = frame + (len(sequence) - frame) // 3 * 3
    return tuple(
        Codon(
            number=n,
            nt_index=i,
            bases=sequence[i:i + 3],
            aas=translate_codon(sequence[i:i + 3]),
        )
        for n, i in enumerate(range(frame, end, 3), start=1)
    )


def _stop_count(codons: tuple[Codon, ...]) -> int:
    return sum(c.aas == (STOP,) for c in codons)


# Translate the whole sequence in its best reading frame.
def translate(sequence: str) -> Translation:
    sequence = sequence.upper()
    frames = [_codons(sequence, frame) for frame in (0, 1, 2)]
    stops = tuple(_stop_count(codons) for codons in frames)
    frame = stops.index(min(stops))  # first minimum, so frame 0 wins ties
    codons = frames[frame]
    end = frame + len(codons) * 3
    return Translation(
        frame=frame,
        codons=codons,
        leading=sequence[:frame],
        trailing=sequence[end:],
        stops_per_frame=stops,
    )
