# Samples

FASTA files for the demo CLI (`python -m app.demo <step> <fasta>`) and the tests.

## `stanford/`: real sequences, unchanged

From the Stanford HIVdb Genotype-Rx dataset for RT:
<https://hivdb.stanford.edu/_wrapper/download/GenoRxDatasets/RT.txt>
(tab-separated; the `NASeq` column converted to FASTA). Taken from the first
4 MB of the file on 2026-12-05.

Each file is named after its GenBank accession, viewable at
`https://www.ncbi.nlm.nih.gov/nuccore/<accession>`. The header keeps the
subtype and the source; the sequence is exactly as Stanford published it.

| File | Subtype | Length | Notes |
|---|---|---|---|
| `AF013426` | B | 651 nt | starts mid-RT |
| `AF047283` | B | 909 nt | |
| `AF088087` | B | 855 nt | 3 mixed bases |
| `AF088093` | B | 861 nt | 14 mixed bases |
| `AF090532` | B | 627 nt | starts mid-RT |
| `U46016` | C | 1,680 nt | full-length RT, non-B |
| `AF169084` | C | 600 nt | 7.3% mixed bases (parser rejects) |
| `AF009375` | B | 891 nt | contains `.` (parser rejects) |

None of these include the protease region: Stanford's RT file holds RT only.

## `altered/`: sequences changed on purpose

Named after the accession they came from. The header line says what was changed.

| File | Change |
|---|---|
| `K03455_patient_001` | HXB2 reference: protease (99 codons) + RT codons 1-240, 1,017 nt, with Y181C (`TAT`→`TGT`) and M184V (`ATG`→`GTG`). The lab-style read the frontend demo describes. |
| `K03455_patient_001_frameshift` | `patient_001` with the first base of RT codon 120 deleted (QC: frameshift) |
| `AF047283_stop` | `TAA` inserted after RT codon 150 (QC: stop codon) |
| `AF047283_truncated` | cut to RT codons 1-200 (QC: coverage) |
| `AF013426_gap` | `-` put at position 88 |
| `AF013426_digit` | `7` put at position 51 |
| `AF047283_short` | cut to the first 212 nt |
| `AF047283_empty` | header only, sequence removed |
| `AF090532_noheader` | header line removed |
| `U46016_protein` | translated to protein (560 aa) |
| `AF013426_AF047283_AF090532` | three unchanged records in one file |
