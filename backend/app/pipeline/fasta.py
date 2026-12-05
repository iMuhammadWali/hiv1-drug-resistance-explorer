# Step 1: parse and validate FASTA text.
#
# Accepted, not errors:
#   - lowercase -> uppercased
#   - any whitespace / CRLF  -> stripped (inside lines too)
#   - IUPAC mixed bases -> kept, counted with their positions (policy 'flag')

# Rejected, checked in this order (first problem wins):
#   empty -> several records -> no header (single record only) -> header without bases ->
#   looks like protein -> gap / invalid character (first one, left to right) ->
#   too short -> too long -> too many mixed bases

# Every message is shown to the user as written.

from __future__ import annotations

import re
from dataclasses import dataclass

MIN_NT = 300
MAX_NT = 10_000
# Share of mixed bases above which the sample is rejected. Mixtures are normal
# in real HIV samples (several virus variants in one patient); far more than
# that points to contamination or a poor read.
MAX_MIXED_FRACTION = 0.10
# Share of protein-only letters above which the input is called a protein.
PROTEIN_LETTER_FRACTION = 0.10

PLAIN = frozenset("ACGT")
MIXED = frozenset("RYSWKMBDHVN")
# Letters that are amino acids but never nucleotide codes.
PROTEIN_ONLY = frozenset("EFIJLOPQXZ")

DEFAULT_ID = "pasted_sequence"

_WHITESPACE = re.compile(r"\s+")


# Input a person must fix. str(err) is the message shown in the UI.
class FastaError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedFasta:
    id: str
    sequence: str
    # (1-based position, base) for every mixed base, in sequence order.
    ambiguous: tuple[tuple[int, str], ...] = ()

    @property
    def length_nt(self) -> int:
        return len(self.sequence)

    @property
    def ambiguous_count(self) -> int:
        return len(self.ambiguous)

    # Non-fatal notes for the response's `warnings` list.
    @property
    def warnings(self) -> tuple[str, ...]:
        if not self.ambiguous:
            return ()
        return (f"{_share(self.ambiguous_count, self.length_nt, 'bases')} are ambiguous.",)


# 0.0373 -> '3.7', 0.1101 -> '11'
def _pct(fraction: float) -> str:
    text = f"{fraction * 100:.1f}"
    return text[:-2] if text.endswith(".0") else text


# _share(38, 1017, "bases") -> '38 of 1,017 bases (3.7%)'
def _share(part: int, whole: int, noun: str = "") -> str:
    noun = f" {noun}" if noun else ""
    return f"{part:,} of {whole:,}{noun} ({_pct(part / whole)}%)"


# Validate FASTA text and return its single record, or raise FastaError.
def parse_fasta(text: str) -> ParsedFasta:
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]

    if not lines:
        raise FastaError("No sequence found. Paste or upload a FASTA file.")

    headers = [line for line in lines if line.startswith(">")]
    if len(headers) > 1:
        raise FastaError(
            f"Found {len(headers)} sequences. Upload one patient sequence at a time."
        )

    # Only reached with at most one record.
    if not lines[0].startswith(">"):
        raise FastaError("FASTA must start with a header line beginning with >.")

    header_words = headers[0][1:].split()
    seq_id = header_words[0] if header_words else DEFAULT_ID

    sequence = _WHITESPACE.sub("", "".join(lines[1:])).upper()
    if not sequence:
        raise FastaError(f"Record {seq_id} has no sequence.")

    letters = [c for c in sequence if c.isalpha()]
    protein_letters = sum(c in PROTEIN_ONLY for c in letters)
    if letters and protein_letters / len(letters) > PROTEIN_LETTER_FRACTION:
        raise FastaError("This looks like a protein sequence. Upload DNA.")

    ambiguous: list[tuple[int, str]] = []
    for pos, base in enumerate(sequence, start=1):
        if base in PLAIN:
            continue
        if base in MIXED:
            ambiguous.append((pos, base))
        elif base == "-":
            raise FastaError(
                f"Gap character at position {pos}. Upload an unaligned sequence."
            )
        else:
            raise FastaError(f"Invalid character '{base}' at position {pos}.")

    # Every character is now a valid base, so the length is a true nt count.
    n = len(sequence)
    if n < MIN_NT:
        raise FastaError(f"Sequence is {n:,} nt. At least {MIN_NT} nt are needed.")

    if n > MAX_NT:
        raise FastaError(
            f"Sequence is {n:,} nt, too long for the protease and RT region. "
            f"The maximum is {MAX_NT:,} nt."
        )

    if len(ambiguous) / n > MAX_MIXED_FRACTION:
        raise FastaError(
            f"Too many mixed bases ({_pct(len(ambiguous) / n)}%), "
            "sample may be contaminated or low quality."
        )

    return ParsedFasta(id=seq_id, sequence=sequence, ambiguous=tuple(ambiguous))
