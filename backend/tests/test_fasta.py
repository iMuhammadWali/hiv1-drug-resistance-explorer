# Step 1: FASTA parsing and validation.

import pytest

from app.pipeline.fasta import FastaError, ParsedFasta, parse_fasta

GOOD = "ACGT" * 75  # 300 nt, exactly the minimum


def fasta(seq: str, header: str = ">patient_001") -> str:
    return f"{header}\n{seq}\n"


def rejects(text: str) -> str:
    with pytest.raises(FastaError) as info:
        parse_fasta(text)
    return str(info.value)


# A sequence of `total` nt whose first `mixed` bases are N.
def with_mixed(total: int, mixed: int) -> str:
    return "N" * mixed + ("ACGT" * total)[: total - mixed]


# ---- accepted --------------------------------------------------------------

def test_valid_record():
    result = parse_fasta(">patient_001 some description\n" + GOOD)
    assert result == ParsedFasta(id="patient_001", sequence=GOOD)
    assert result.length_nt == 300
    assert result.warnings == ()


def test_lowercase_whitespace_and_crlf_are_cleaned():
    messy = ">s1\r\n" + GOOD[:150].lower() + "\r\n\t\r\n  " + " ".join(GOOD[150:]) + " \t\r\n"
    assert parse_fasta(messy).sequence == GOOD


def test_bare_header_gets_default_id():
    assert parse_fasta(fasta(GOOD, ">")).id == "pasted_sequence"


def test_mixed_bases_are_accepted_with_positions():
    seq = "R" + GOOD[1:10] + "y" + GOOD[11:]
    result = parse_fasta(fasta(seq))
    assert result.ambiguous == ((1, "R"), (11, "Y"))
    assert result.ambiguous_count == 2


def test_mixed_bases_within_limit_give_a_warning():
    result = parse_fasta(fasta(with_mixed(1017, 38)))
    assert result.warnings == ("38 of 1,017 bases (3.7%) are ambiguous.",)


def test_fully_clean_sequence_passes():
    result = parse_fasta(fasta(with_mixed(1000, 0)))
    assert result.ambiguous_count == 0 and result.warnings == ()


def test_5_percent_mixed_passes():
    assert parse_fasta(fasta(with_mixed(1000, 50))).ambiguous_count == 50


def test_exactly_10_percent_mixed_passes():
    assert parse_fasta(fasta(with_mixed(1000, 100))).ambiguous_count == 100


# ---- rejected --------------------------------------------------------------

@pytest.mark.parametrize("text", ["", "   \n\t\r\n"])
def test_empty(text):
    assert rejects(text) == "No sequence found. Paste or upload a FASTA file."


def test_no_header():
    assert rejects(GOOD) == "FASTA must start with a header line beginning with >."


def test_sequence_before_header():
    assert rejects("ACGT\n>late\n" + GOOD) == (
        "FASTA must start with a header line beginning with >."
    )


def test_multiple_records():
    assert rejects(fasta(GOOD, ">a") + fasta(GOOD, ">b") + fasta(GOOD, ">c")) == (
        "Found 3 sequences. Upload one patient sequence at a time."
    )


def test_several_records_checked_before_missing_header():
    text = "ACGT\n" + fasta(GOOD, ">a") + fasta(GOOD, ">b")
    assert rejects(text) == "Found 2 sequences. Upload one patient sequence at a time."


def test_header_without_bases():
    assert rejects(">patient_001 desc\n  \n") == "Record patient_001 has no sequence."


def test_gap_character():
    seq = GOOD[:87] + "-" + GOOD[88:]
    assert rejects(fasta(seq)) == "Gap character at position 88. Upload an unaligned sequence."


def test_digit():
    seq = GOOD[:50] + "7" + GOOD[51:]
    assert rejects(fasta(seq)) == "Invalid character '7' at position 51."


def test_position_counts_bases_not_raw_text():
    # Spaces and line breaks are stripped before positions are counted.
    assert rejects(fasta("AC GT\nA*" + GOOD)) == "Invalid character '*' at position 6."


def test_stray_protein_letter_in_dna_is_an_invalid_character():
    assert rejects(fasta(GOOD[:9] + "E" + GOOD[10:])) == (
        "Invalid character 'E' at position 10."
    )


def test_protein():
    protein = "PISPIETVPVKLKPGMDGPKVKQWPLTEEKIKALVEICTEMEKEGKISKIGPENPYNTPVFAIKKKDSTKWRKLVDF"
    assert rejects(fasta(protein * 5)) == "This looks like a protein sequence. Upload DNA."


def test_15_percent_mixed_is_rejected():
    assert rejects(fasta(with_mixed(1000, 150))) == (
        "Too many mixed bases (15%), sample may be contaminated or low quality."
    )


def test_just_over_the_mixed_limit_is_rejected():
    assert rejects(fasta(with_mixed(1000, 101))).startswith("Too many mixed bases (10.1%)")


def test_too_short():
    assert rejects(fasta(GOOD[:212])) == "Sequence is 212 nt. At least 300 nt are needed."


def test_bad_characters_checked_before_length():
    assert rejects(fasta("AC-7" * 10)) == (
        "Gap character at position 3. Upload an unaligned sequence."
    )


def test_short_protein_is_called_a_protein():
    assert rejects(fasta("PISPIETVPVKLKPGMDGPKVKQWPLTEEKIKALVE")) == (
        "This looks like a protein sequence. Upload DNA."
    )


def test_too_long():
    assert rejects(fasta("ACGT" * 2600)) == (
        "Sequence is 10,400 nt, too long for the protease and RT region. "
        "The maximum is 10,000 nt."
    )
