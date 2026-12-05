# Step 5: call mutations from the aligned RT columns.
#
# Every aligned RT column that differs from HXB2 is sorted into one list:
#   mutations  observed != (ref_aa,): a substitution, or a mixture of options
#              (a mixture that still holds the reference is reported, since the
#              virus may carry the other residue)
#   indels     insertions and deletions; scored by HIVDB's indel rules
#   ambiguous  a codon with more than MAX_OPTIONS possible amino acids; it
#              cannot be called, so it is shown and otherwise ignored
#
# A column whose only option is a stop is left out (QC rejects those).
# No filtering by position or drug, and no scoring: every difference is listed.
#
# Mutation maps straight onto the frontend's Mutation (types.ts):
#   notation -> id, position -> position, ref_aa -> refAa, codon -> codon,
#   nt_index -> ntIndex, and altAa from observed.
# nt_index here is the offset in the submitted sequence; the response wants it
# relative to the trimmed sequence, which the API step shifts.

from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.align import AlignedColumn, Alignment
from app.pipeline.translate import STOP, Translation

# A codon with more possible amino acids than this cannot be called.
MAX_OPTIONS = 4


@dataclass(frozen=True)
class Mutation:
    # RT position.
    position: int
    ref_aa: str
    # Every amino acid the codon can code for, sorted.
    observed: tuple[str, ...]
    # 'M184V', or 'M184[M/V]' for a mixture.
    notation: str
    # 1-based codon number in the Translation.
    codon_index: int
    # 0-based offset of the codon's first base in the submitted sequence.
    nt_index: int
    # The codon's bases, e.g. 'GTG' or 'RTG'.
    codon: str


@dataclass(frozen=True)
class Indel:
    # RT position: the deleted one, or the one an insertion follows.
    position: int
    # 'insertion' or 'deletion'.
    kind: str
    # '67del', or '69_70insS' (all residues inserted after the same position).
    notation: str
    # Inserted residues, one tuple of options each; () for a deletion.
    inserted: tuple[tuple[str, ...], ...]
    # First inserted codon's number and nt offset; None for a deletion.
    codon_index: int | None
    nt_index: int | None


@dataclass(frozen=True)
class AmbiguousCodon:
    position: int
    ref_aa: str
    bases: str
    codon_index: int
    nt_index: int


@dataclass(frozen=True)
class MutationReport:
    mutations: tuple[Mutation, ...]
    indels: tuple[Indel, ...]
    ambiguous: tuple[AmbiguousCodon, ...]


# ('V',) -> 'V', ('M', 'V') -> '[M/V]'
def _residues(options: tuple[str, ...]) -> str:
    return options[0] if len(options) == 1 else f"[{'/'.join(sorted(options))}]"


def call_mutations(translation: Translation, alignment: Alignment) -> MutationReport:
    codons = {c.number: c for c in translation.codons}
    mutations: list[Mutation] = []
    indels: list[Indel] = []
    ambiguous: list[AmbiguousCodon] = []
    # Insertion columns after the same RT position, collected into one Indel.
    inserted: dict[int, list[AlignedColumn]] = {}

    for column in alignment.columns:
        if column.is_insertion:
            inserted.setdefault(column.position, []).append(column)
            continue
        if column.is_deletion:
            indels.append(Indel(column.position, "deletion", f"{column.position}del", (), None, None))
            continue

        codon = codons[column.codon_index]
        if len(column.observed) > MAX_OPTIONS:
            ambiguous.append(AmbiguousCodon(
                column.position, column.ref_aa, codon.bases, codon.number, codon.nt_index,
            ))
        elif column.observed != (column.ref_aa,) and column.observed != (STOP,):
            mutations.append(Mutation(
                position=column.position,
                ref_aa=column.ref_aa,
                observed=column.observed,
                notation=f"{column.ref_aa}{column.position}{_residues(column.observed)}",
                codon_index=codon.number,
                nt_index=codon.nt_index,
                codon=codon.bases,
            ))

    for position, columns in inserted.items():
        first = codons[columns[0].codon_index]
        residues = "".join(_residues(c.observed) for c in columns)
        indels.append(Indel(
            position, "insertion", f"{position}_{position + 1}ins{residues}",
            tuple(c.observed for c in columns), first.number, first.nt_index,
        ))

    # sorted() is stable, so a deletion and an insertion at one position keep column order.
    return MutationReport(
        mutations=tuple(sorted(mutations, key=lambda m: m.position)),
        indels=tuple(sorted(indels, key=lambda i: i.position)),
        ambiguous=tuple(sorted(ambiguous, key=lambda a: a.position)),
    )
