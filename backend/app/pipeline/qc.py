# Step 4: quality control. Can the translated, aligned sequence be trusted?
#
# Checks, in order; the first failure is the one reported:
#   1. not HIV-1 RT   overall identity of the aligned RT columns is too low
#   2. frameshift     some window of WINDOW columns is too unlike the reference
#   3. coverage       the RT range that resistance positions need is not covered
#   4. stop codon     a codon that can only be a stop
#
# Identity: a column matches when the reference amino acid is one of the
# observed options, so a mixture that includes the reference residue counts
# as a match. Insertion and deletion columns count as not matching.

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
REQUIRED_RT = (41, 230)


@dataclass(frozen=True)
class QCResult:
    ok: bool
    # A sentence a person can read; None when ok.
    reason: str | None
    # Which check failed: "not_hiv", "frameshift", "coverage", "stop_codon"; None when ok.
    check: str | None
    # Fraction of aligned RT columns that match the reference, 0.0 to 1.0.
    identity: float
    # (RT position of the window's first column, identity) for every window.
    windows: tuple[tuple[int, float], ...]


def _matches(column: AlignedColumn) -> bool:
    return not column.gap and column.ref_aa in column.observed


def _windows(hits: list[bool], columns: tuple[AlignedColumn, ...]) -> tuple[tuple[int, float], ...]:
    if not columns:
        return ()
    width = min(WINDOW, len(columns))
    count = sum(hits[:width])
    windows = [(columns[0].position, count / width)]
    for k in range(1, len(columns) - width + 1):
        count += hits[k + width - 1] - hits[k - 1]
        windows.append((columns[k].position, count / width))
    return tuple(windows)


def run_qc(translation: Translation, alignment: Alignment) -> QCResult:
    columns = alignment.columns
    hits = [_matches(c) for c in columns]
    identity = sum(hits) / len(columns) if columns else 0.0
    windows = _windows(hits, columns)

    def fail(check: str, reason: str) -> QCResult:
        return QCResult(False, reason, check, identity, windows)

    if identity < MIN_IDENTITY:
        return fail(
            "not_hiv",
            "This does not look like HIV-1 reverse transcriptase "
            "(or the reading frame is broken very early).",
        )

    for k, (_, window_identity) in enumerate(windows):
        if window_identity < MIN_WINDOW_IDENTITY:
            # Report where matching stops: the first non-matching column in
            # the window, not the window's start, which sits up to WINDOW
            # columns earlier.
            first_bad = next(c for c, hit in zip(columns[k:], hits[k:]) if not hit)
            return fail(
                "frameshift",
                f"The sequence stops matching the reference near RT position "
                f"{first_bad.position}. Possible frameshift.",
            )

    first, last = REQUIRED_RT
    rt_range = alignment.rt_range
    if rt_range is None or rt_range[0] > first or rt_range[1] < last:
        covered = f"{rt_range[0]} to {rt_range[1]}" if rt_range else "none"
        return fail(
            "coverage",
            f"Positions {first} to {last} of RT are not all covered (covered: {covered}).",
        )

    for codon in translation.codons:
        if codon.aas == (STOP,):
            return fail(
                "stop_codon",
                f"Stop codon at codon {codon.number}. The sequence may be damaged.",
            )

    return QCResult(True, None, None, identity, windows)
