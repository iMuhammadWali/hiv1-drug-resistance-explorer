# Build data/reference.json: HXB2 protease (PR) and reverse transcriptase (RT).
#
#     python -m scripts.build_reference            # downloads K03455.1 from NCBI
#     python -m scripts.build_reference <fasta>    # or reads a saved copy
#
# Nothing is typed by hand. The genome is translated, RT is found by its
# N-terminal motif, PR is the 99 codons before it, and every landmark below is
# asserted before anything is written.

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

from app.pipeline.translate import translate_codon

ACCESSION = "K03455.1"
URL = (
    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    f"?db=nuccore&id={ACCESSION}&rettype=fasta&retmode=text"
)
OUT = Path(__file__).resolve().parent.parent / "data" / "reference.json"

PR_LENGTH = 99
RT_LENGTH = 560
RT_START_MOTIF = "PISPIETV"


def read_genome(source: str | None) -> str:
    if source:
        text = Path(source).read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(URL, timeout=60) as response:
            text = response.read().decode("ascii")
    lines = text.strip().splitlines()
    assert lines[0].startswith(f">{ACCESSION}"), lines[0]
    return "".join(lines[1:]).upper()


def protein(nucleotides: str) -> str:
    return "".join(translate_codon(nucleotides[i:i + 3])[0] for i in range(0, len(nucleotides), 3))


def find_rt_start(genome: str) -> int:
    hits = []
    for frame in range(3):
        prot = protein(genome[frame:frame + (len(genome) - frame) // 3 * 3])
        at = prot.find(RT_START_MOTIF)
        if at != -1:
            hits.append(frame + at * 3)
    assert len(hits) == 1, f"expected one RT start, found {hits}"
    return hits[0]


def main(argv: list[str]) -> None:
    genome = read_genome(argv[0] if argv else None)
    rt_start = find_rt_start(genome)
    pr_start = rt_start - PR_LENGTH * 3

    pr_nt = genome[pr_start:rt_start]
    rt_nt = genome[rt_start:rt_start + RT_LENGTH * 3]
    pr, rt = protein(pr_nt), protein(rt_nt)

    # Landmarks: published HXB2 coordinates and well-known residues.
    assert len(genome) == 9719
    assert (pr_start + 1, rt_start + 1, rt_start + RT_LENGTH * 3) == (2253, 2550, 4229)
    assert pr.startswith("PQVTLWQRP") and pr.endswith("TLNF")
    assert rt.startswith(RT_START_MOTIF) and rt.endswith("KVL")
    assert "*" not in pr + rt
    assert pr[24:27] == "DTG"                       # PR active site, 25-27
    assert rt[182:186] == "YMDD"                    # RT active site, 183-186
    assert (rt[40], rt[102], rt[180], rt[183]) == ("M", "K", "Y", "M")  # 41, 103, 181, 184

    reference = {
        "name": "HXB2",
        "accession": ACCESSION,
        "source": URL,
        "retrieved": date.today().isoformat(),
        "genes": {
            "PR": {"start_nt": pr_start + 1, "protein": pr, "nucleotides": pr_nt},
            "RT": {"start_nt": rt_start + 1, "protein": rt, "nucleotides": rt_nt},
        },
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.name}: PR {len(pr)} aa from nt {pr_start + 1}, RT {len(rt)} aa from nt {rt_start + 1}")


if __name__ == "__main__":
    main(sys.argv[1:])
