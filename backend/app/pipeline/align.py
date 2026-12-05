# Step 3: align the translated input to the HXB2 PR+RT reference protein.
#
# Our own semi-global dynamic programming (Gotoh, affine gaps), in numpy:
#   - score: BLOSUM62; a mixed position scores with its best-scoring option
#   - gaps: a gap of length L costs GAP_OPEN + (L - 1) * GAP_EXTEND
#   - free end gaps on both sequences: the input may start late or end early,
#     and may run past the reference at either end, at no cost
#
# Output: one AlignedColumn per RT column. Protease columns are dropped.
# Insertions and deletions are listed (gap=True); the score step uses HIVDB's indel rules.
#
# Matrices are (query + 1) x (reference + 1); row i is query residue i,
# column j is reference residue j, both 1-based inside the matrix.
#   M[i, j]   best score ending with query i aligned to reference j
#   Ix[i, j]  ... ending with query i against a gap   (insertion in the input)
#   Iy[i, j]  ... ending with reference j against a gap (deletion in the input)
# Row 0 and column 0 of M are 0: an alignment may start anywhere on the edge.

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.pipeline.blosum62 import INDEX, MATRIX
from app.pipeline.translate import Translation
from app.reference import Reference

GAP_OPEN = -10
GAP_EXTEND = -1
GAP = "-"

# Stands for minus infinity; far from int32 limits even after adding penalties.
_NEG = -(10 ** 8)

# Traceback states.
MATCH, INSERT, DELETE = "M", "Ix", "Iy"


@dataclass(frozen=True)
class DPResult:
    score: int
    # Aligned pairs, 0-based: (query, reference), (query, None) for an
    # insertion, (None, reference) for a deletion. Covers the aligned region only.
    path: tuple[tuple[int | None, int | None], ...]
    # Matrix cells (i, j) visited by the traceback, end first.
    cells: tuple[tuple[int, int], ...]
    S: np.ndarray
    M: np.ndarray
    Ix: np.ndarray
    Iy: np.ndarray

    # Best score per cell over the three states, as usually drawn.
    @property
    def H(self) -> np.ndarray:
        return np.maximum(np.maximum(self.M, self.Ix), self.Iy)


# Substitution score of every query position against every reference residue.
# A query position is a tuple of possible amino acids; the best one counts.
def score_matrix(query: Sequence[tuple[str, ...]], reference: str) -> np.ndarray:
    ref_idx = np.array([INDEX[aa] for aa in reference], dtype=np.intp)
    S = np.empty((len(query), len(reference)), dtype=np.int32)
    rows: dict[tuple[str, ...], np.ndarray] = {}
    for i, options in enumerate(query):
        row = rows.get(options)
        if row is None:
            opt_idx = [INDEX[aa] for aa in options]
            row = rows[options] = MATRIX[opt_idx][:, ref_idx].max(axis=0)
        S[i] = row
    return S


def semi_global(query: Sequence[tuple[str, ...]], reference: str) -> DPResult:
    n, m = len(query), len(reference)
    S = score_matrix(query, reference)
    M = np.full((n + 1, m + 1), _NEG, dtype=np.int32)
    Ix = np.full((n + 1, m + 1), _NEG, dtype=np.int32)
    Iy = np.full((n + 1, m + 1), _NEG, dtype=np.int32)
    M[0, :] = 0
    M[:, 0] = 0

    cols = np.arange(m + 1, dtype=np.int64)
    for i in range(1, n + 1):
        h_prev = np.maximum(np.maximum(M[i - 1], Ix[i - 1]), Iy[i - 1])
        M[i, 1:] = S[i - 1] + h_prev[:-1]
        Ix[i, 1:] = np.maximum(
            np.maximum(M[i - 1, 1:], Iy[i - 1, 1:]) + GAP_OPEN,
            Ix[i - 1, 1:] + GAP_EXTEND,
        )
        # A horizontal gap ending at j opened after some k < j in this row:
        #   Iy[i, j] = max_k (max(M, Ix)[i, k] + GAP_OPEN + (j - 1 - k) * GAP_EXTEND)
        # which is a running maximum, so the whole row is one vector op.
        # (Opening from Iy itself is never better, because GAP_OPEN <= GAP_EXTEND.)
        base = np.maximum(M[i], Ix[i]).astype(np.int64) - cols * GAP_EXTEND
        best = np.maximum.accumulate(base)
        Iy[i, 1:] = GAP_OPEN + (cols[1:] - 1) * GAP_EXTEND + best[:-1]

    # Free end gaps: the alignment may end anywhere on the last row or column.
    H = np.maximum(np.maximum(M, Ix), Iy)
    j_end = int(np.argmax(H[n]))
    i_end = int(np.argmax(H[:, m]))
    if H[n, j_end] >= H[i_end, m]:
        i, j = n, j_end
    else:
        i, j = i_end, m
    score = int(H[i, j])

    state = _best_state(M, Ix, Iy, i, j, int(H[i, j]))
    path: list[tuple[int | None, int | None]] = []
    cells: list[tuple[int, int]] = []
    while i > 0 and j > 0:
        cells.append((i, j))
        if state == MATCH:
            path.append((i - 1, j - 1))
            target = int(M[i, j]) - int(S[i - 1, j - 1])
            i, j = i - 1, j - 1
            if i == 0 or j == 0:
                break
            state = _best_state(M, Ix, Iy, i, j, target)
        elif state == INSERT:
            path.append((i - 1, None))
            value = int(Ix[i, j])
            i -= 1
            if i == 0:
                break
            if int(M[i, j]) + GAP_OPEN == value:
                state = MATCH
            elif int(Ix[i, j]) + GAP_EXTEND == value:
                state = INSERT
            else:
                state = DELETE
        else:
            path.append((None, j - 1))
            value = int(Iy[i, j])
            j -= 1
            if j == 0:
                break
            if int(M[i, j]) + GAP_OPEN == value:
                state = MATCH
            elif int(Iy[i, j]) + GAP_EXTEND == value:
                state = DELETE
            else:
                state = INSERT

    return DPResult(
        score=score, path=tuple(reversed(path)), cells=tuple(cells),
        S=S, M=M, Ix=Ix, Iy=Iy,
    )


# The state holding `value` at (i, j), preferring a match on ties.
def _best_state(M, Ix, Iy, i: int, j: int, value: int) -> str:
    if int(M[i, j]) == value:
        return MATCH
    if int(Ix[i, j]) == value:
        return INSERT
    return DELETE


@dataclass(frozen=True)
class AlignedColumn:
    # RT position. For an insertion, the RT position the inserted residue follows.
    position: int
    # Reference amino acid, or '-' for an insertion.
    ref_aa: str
    # Every amino acid the input codon can code for; () for a deletion.
    observed: tuple[str, ...]
    # 1-based codon number in the Translation; None for a deletion.
    codon_index: int | None
    # True for an insertion or a deletion.
    gap: bool

    @property
    def is_insertion(self) -> bool:
        return self.ref_aa == GAP

    @property
    def is_deletion(self) -> bool:
        return not self.observed

    @property
    def is_match(self) -> bool:
        return not self.gap and self.observed == (self.ref_aa,)


@dataclass(frozen=True)
class Alignment:
    score: int
    columns: tuple[AlignedColumn, ...]

    # First and last RT position covered, or None if no RT column aligned.
    @property
    def rt_range(self) -> tuple[int, int] | None:
        positions = [c.position for c in self.columns if not c.is_insertion]
        return (positions[0], positions[-1]) if positions else None

    @property
    def differences(self) -> tuple[AlignedColumn, ...]:
        return tuple(c for c in self.columns if not c.is_match)


def align(translation: Translation, reference: Reference) -> Alignment:
    query = [codon.aas for codon in translation.codons]
    dp = semi_global(query, reference.protein)
    pr_len = len(reference.pr)
    protein = reference.protein

    columns: list[AlignedColumn] = []
    last_ref: int | None = None
    for qi, rj in dp.path:
        if rj is not None:
            last_ref = rj
        # Protease columns, and insertions that follow a protease residue, are dropped.
        if last_ref is None or last_ref < pr_len:
            continue
        position = last_ref - pr_len + 1
        if rj is None:
            columns.append(AlignedColumn(
                position, GAP, query[qi], translation.codons[qi].number, gap=True,
            ))
        elif qi is None:
            columns.append(AlignedColumn(position, protein[rj], (), None, gap=True))
        else:
            columns.append(AlignedColumn(
                position, protein[rj], query[qi], translation.codons[qi].number, gap=False,
            ))
    return Alignment(score=dp.score, columns=tuple(columns))
