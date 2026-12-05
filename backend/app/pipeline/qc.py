# Step 4: quality control. Can the translated, aligned sequence be trusted?
#
# Checks, in order; the first failure is the one reported:
#   1. identity     overall identity of the aligned RT columns is too low
#   2. frameshift   some window of WINDOW columns is too unlike the reference
#   3. coverage     RT COVER_FROM to COVER_TO is not covered
#   4. stop         a codon whose options are all stops (TAA, TAR; not YAA)
#
# Identity: a column matches when the reference amino acid is one of the
# observed options, so a mixture that includes the reference residue counts
# as a match. Gap columns inside the alignment count as not matching; gap
# columns at either end are trimmed first. The free overhang never becomes
# a column (align() only returns the aligned region).
#
# In-frame indels (a multiple of 3 nt) only add or remove whole columns and
# are not failed here. run_qc never raises: every input gives a QCResult.

from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.align import AlignedColumn, Alignment
from app.pipeline.translate import STOP, Translation

# Below this overall identity, the input is not HIV-1 RT.
MIN_IDENTITY = 0.30
# Width of the sliding window, in aligned RT columns.
WINDOW = 20
# Below this identity in any window, the reading frame is probably broken.
MIN_WINDOW_IDENTITY = 0.50
# RT positions that must be covered.
COVER_FROM = 41
COVER_TO = 230


@dataclass(frozen=True)
class QCResult:
    ok: bool
    # A sentence a person can read; None when ok.
    reason: str | None
    # Which check failed: "identity", "frameshift", "coverage", "stop"; None when ok.
    check: str | None
    # Fraction of aligned RT columns that match the reference, 0.0 to 1.0.
    identity: float
    # Lowest window identity, and the RT position of that window's first column.
    worst_window: float
    worst_window_start: int | None
    # First and last RT position covered, or None if no RT column aligned.
    rt_range: tuple[int, int] | None


def _matches(column: AlignedColumn) -> bool:
    return not column.gap and column.ref_aa in column.observed


# The columns with gap columns at both ends removed.
def scored_columns(alignment: Alignment) -> tuple[AlignedColumn, ...]:
    columns = alignment.columns
    start, end = 0, len(columns)
    while start < end and columns[start].gap:
        start += 1
    while end > start and columns[end - 1].gap:
        end -= 1
    return columns[start:end]


# (RT position of the window's first column, identity) for every window,
# sliding one column at a time. Fewer than WINDOW columns make one window.
def windows(columns: tuple[AlignedColumn, ...]) -> tuple[tuple[int, float], ...]:
    if not columns:
        return ()
    hits = [_matches(c) for c in columns]
    width = min(WINDOW, len(columns))
    count = sum(hits[:width])
    result = [(columns[0].position, count / width)]
    for k in range(1, len(columns) - width + 1):
        count += hits[k + width - 1] - hits[k - 1]
        result.append((columns[k].position, count / width))
    return tuple(result)


def run_qc(translation: Translation, alignment: Alignment) -> QCResult:
    columns = scored_columns(alignment)
    hits = [_matches(c) for c in columns]
    identity = sum(hits) / len(columns) if columns else 0.0
    all_windows = windows(columns)
    worst = min(all_windows, key=lambda w: w[1]) if all_windows else (None, 0.0)
    rt_range = alignment.rt_range

    def result(check: str | None = None, reason: str | None = None) -> QCResult:
        return QCResult(check is None, reason, check, identity, worst[1], worst[0], rt_range)

    if identity < MIN_IDENTITY:
        return result(
            "identity",
            "Sequence does not look like HIV-1 RT, or the reading frame is broken very early.",
        )

    for k, (_, window_identity) in enumerate(all_windows):
        if window_identity < MIN_WINDOW_IDENTITY:
            # Name where matching stops: the first non-matching column in the
            # window, not the window's start, which sits up to WINDOW columns earlier.
            first_bad = next(c for c, hit in zip(columns[k:], hits[k:]) if not hit)
            return result("frameshift", f"Likely frameshift near RT position {first_bad.position}.")

    if rt_range is None or rt_range[0] > COVER_FROM or rt_range[1] < COVER_TO:
        covers = f"{rt_range[0]}-{rt_range[1]}" if rt_range else "none"
        return result("coverage", f"Sequence must cover RT {COVER_FROM}-{COVER_TO}; covers {covers}.")

    positions = {c.codon_index: c.position for c in alignment.columns if c.codon_index is not None}
    for codon in translation.codons:
        if codon.aas == (STOP,):
            position = positions.get(codon.number)
            where = f"RT position {position}" if position is not None else "outside the aligned RT"
            return result("stop", f"Stop codon at codon {codon.number} ({where}).")

    return result()
