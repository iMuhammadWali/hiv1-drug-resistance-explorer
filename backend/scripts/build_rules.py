# Build data/rules.json: Stanford HIVDB penalty scores for the RT drugs we report.
#
#     python -m scripts.build_rules            # downloads the HIVDB algorithm XML
#     python -m scripts.build_rules <url|file> # or another copy of it
#
# Source. The HIVdb pages for single-mutation and combination scores
# (/dr-summary/mut-scores/ and /dr-summary/comb-muts/, NRTI and NNRTI) are a
# JavaScript app with no scores in their HTML: the app renders them from the
# HIVDB algorithm file, which HIVdb publishes next to them as the "XML" format
# of the same algorithm. That file is read here. Nothing is typed by hand.
#
# Every rule is parsed strictly: an unknown token stops the build rather than
# being skipped. Spot values are asserted and printed before anything is written.

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from app.pipeline.score import LEVELS
from app.rules import parse_condition

URL = "https://cms.hivdb.org/prod/downloads/asi/HIVDB_10.2.xml"
PAGES = [
    "https://hivdb.stanford.edu/dr-summary/mut-scores/NRTI/",
    "https://hivdb.stanford.edu/dr-summary/mut-scores/NNRTI/",
    "https://hivdb.stanford.edu/dr-summary/comb-muts/NRTI/",
    "https://hivdb.stanford.edu/dr-summary/comb-muts/NNRTI/",
]
MIXTURE_RULE = (
    "When there is a mixture of two mutations at the same position, the mutation "
    "associated with the largest penalty is scored. Therefore, if a mutation "
    "associated with a negative penalty score is present in a mixture with the "
    "wildtype amino acid at that position, there will be no negative penalty score."
)
OUT = Path(__file__).resolve().parent.parent / "data" / "rules.json"
REFERENCE = OUT.parent / "reference.json"

# Drugs kept, in output order; FTC is stored as a copy of 3TC.
KEEP = ["3TC", "FTC", "TDF", "EFV", "NVP"]
SAME_AS = {"FTC": "3TC"}
# Drug classes acting on RT; their other drugs are listed as unscored.
RT_CLASSES = ["NRTI", "NNRTI"]
# Display names that differ from Stanford's file on purpose: HIVDB 10.2 spells
# DPV "dapirivine"; the drug is dapivirine.
NAME_FIXES = {"DPV": "Dapivirine"}

_TOKEN = re.compile(r"\s*(SCORE|FROM|MAX|AND|=>|\(|\)|,|\d+[A-Za-z]+|-?\d+(?![\dA-Za-z]))")


def read_xml(source: str) -> bytes:
    if source.startswith("http"):
        request = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    return Path(source).read_bytes()


def tokenize(text: str) -> list[str]:
    tokens, at = [], 0
    text = text.strip()
    while at < len(text):
        match = _TOKEN.match(text, at)
        if not match:
            raise ValueError(f"Cannot parse rule text at: {text[at:at + 40]!r}")
        tokens.append(match.group(1))
        at = match.end()
    return tokens


# SCORE FROM ( term, term, ... )
#   term  := MAX ( entry, entry, ... ) | entry
#   entry := condition AND condition ... => integer
def parse_rule(text: str) -> list[list[dict]]:
    tokens = tokenize(text)
    pos = 0

    def expect(token: str) -> None:
        nonlocal pos
        if tokens[pos] != token:
            raise ValueError(f"Expected {token!r}, found {tokens[pos]!r} (token {pos}).")
        pos += 1

    def entry() -> dict:
        nonlocal pos
        when = [tokens[pos]]
        parse_condition(when[0])
        pos += 1
        while tokens[pos] == "AND":
            when.append(tokens[pos + 1])
            parse_condition(when[-1])
            pos += 2
        expect("=>")
        score = int(tokens[pos])
        pos += 1
        return {"when": when, "score": score}

    expect("SCORE")
    expect("FROM")
    expect("(")
    terms = []
    while True:
        if tokens[pos] == "MAX":
            pos += 1
            expect("(")
            group = [entry()]
            while tokens[pos] == ",":
                pos += 1
                group.append(entry())
            expect(")")
            terms.append(group)
        else:
            terms.append([entry()])
        if tokens[pos] == ")":
            pos += 1
            break
        expect(",")
    if pos != len(tokens):
        raise ValueError(f"Unexpected text after the rule: {tokens[pos:]}")
    return terms


def penalty(terms: list[list[dict]], *when: str) -> int:
    for term in terms:
        for e in term:
            if e["when"] == list(when):
                return e["score"]
    raise KeyError(when)


# Indented JSON, but each rule term on one line so the file reads like the rules.
def dump(rules: dict) -> str:
    terms: list[str] = []

    def mark(term: list[dict]) -> str:
        terms.append(json.dumps(term))
        return f"@@term{len(terms) - 1}@@"

    marked = {**rules, "drugs": [
        {**d, "terms": [mark(t) for t in d["terms"]]} if "terms" in d else d for d in rules["drugs"]
    ]}
    return re.sub(r'"@@term(\d+)@@"', lambda m: terms[int(m.group(1))], json.dumps(marked, indent=2))


def main(argv: list[str]) -> None:
    source = argv[0] if argv else URL
    raw = read_xml(source)
    root = ET.fromstring(raw)

    name, version, alg_date = (root.findtext(t) for t in ("ALGNAME", "ALGVERSION", "ALGDATE"))
    assert name == "HIVDB", name

    # Levels: HIVDB's global range must be the one score.py uses.
    global_range = " ".join(root.findtext("DEFINITIONS/GLOBALRANGE").split())
    assert global_range == "(-INF TO 9 => 1, 10 TO 14 => 2, 15 TO 29 => 3, 30 TO 59 => 4, 60 TO INF => 5)", global_range
    assert [m for m, _ in LEVELS] == [60, 30, 15, 10], LEVELS

    classes = {
        c.findtext("NAME"): c.findtext("DRUGLIST").split(",")
        for c in root.findall("DEFINITIONS/DRUGCLASS")
    }
    drug_class = {drug: cls for cls, drugs in classes.items() for drug in drugs}

    blocks = {}
    for drug in root.findall("DRUG"):
        rules = drug.findall("RULE")
        assert len(rules) == 1, drug.findtext("NAME")
        assert rules[0].find("ACTIONS/SCORERANGE/USE_GLOBALRANGE") is not None
        blocks[drug.findtext("NAME")] = (drug.findtext("FULLNAME"), rules[0].findtext("CONDITION"))

    terms = {d: parse_rule(blocks[d][1]) for d in KEEP}
    for copy, original in SAME_AS.items():
        assert terms[copy] == terms[original], f"{copy} differs from {original}"

    # The scorer only sees differences from HXB2, so no rule may name an HXB2 residue.
    rt = json.loads(REFERENCE.read_text(encoding="utf-8"))["genes"]["RT"]["protein"]
    for d in KEEP:
        for term in terms[d]:
            for e in term:
                for c in map(parse_condition, e["when"]):
                    assert rt[c.position - 1] not in c.aas, f"{d}: {c} names HXB2 residue"

    # Spot checks against the values the HIVdb pages show.
    spots = [
        ("3TC", ("184V",), 60), ("3TC", ("65R",), 15), ("TDF", ("65R",), 45),
        ("TDF", ("184V",), -10), ("EFV", ("103N",), 60), ("NVP", ("103N",), 60),
        ("EFV", ("181C",), 30), ("NVP", ("181C",), 60),
        ("TDF", ("41L", "215FY"), 10), ("EFV", ("103R", "179D"), 20),
    ]
    print(f"HIVDB {version} ({alg_date}), sha256 {hashlib.sha256(raw).hexdigest()[:16]}...")
    for drug, when, expected in spots:
        got = penalty(terms[drug], *when)
        print(f"  {drug:4} {' AND '.join(when):<14} {got:>4}  (expected {expected})")
        assert got == expected

    rules = {
        "name": name,
        "version": version,
        "date": alg_date,
        "source": {
            "xml": source,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "downloaded": date.today().isoformat(),
            "pages": PAGES,
            "globalRange": global_range,
            "mixtureRule": MIXTURE_RULE,
        },
        "drugs": [
            {"id": d, "name": blocks[d][0].capitalize(), "drugClass": drug_class[d]}
            | ({"sameAs": SAME_AS[d]} if d in SAME_AS else {"terms": terms[d]})
            for d in KEEP
        ],
        # HIVDB scores these RT drugs too; we list them so the UI can say so.
        "unscoredDrugs": [
            {"id": d, "name": NAME_FIXES.get(d, blocks[d][0].capitalize()), "drugClass": drug_class[d]}
            for cls in RT_CLASSES for d in classes[cls] if d not in KEEP
        ],
    }
    OUT.write_text(dump(rules) + "\n", encoding="utf-8", newline="\n")
    counts = ", ".join(f"{d} {len(terms[d])}" for d in KEEP if d not in SAME_AS)
    print(f"wrote {OUT.name}: terms per drug: {counts}; FTC = 3TC")


if __name__ == "__main__":
    main(sys.argv[1:])
