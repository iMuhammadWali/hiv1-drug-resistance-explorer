# Step 7: the whole pipeline, FASTA text in, AnalysisResponse out.
#
# Runs parse -> translate -> align -> QC -> mutations -> score (HIVDB rules and
# our own model) and returns a
# plain dict shaped exactly like AnalysisResponse in
# ../frontend/src/domain/types.ts (camelCase, lists, no tuples or dataclasses),
# so it can go straight to json.dumps. Same input, same output.
#
# Input a person must fix, or a sequence QC does not trust, raises
# AnalysisError with the step's own message.
#
# How our results fit the type:
#   sequence.nucleotides  one codon per RT position from codonOffset on, read
#                         from the alignment: inserted codons are left out and
#                         a deleted position is '---'. So codon N always sits
#                         at (N - codonOffset) * 3, which is what the UI uses,
#                         and mutation.ntIndex is that offset.
#   mutation.altAa        the mutant option, or several joined by '/' ('I/M')
#                         for a mixture of two mutants; the wildtype is left out.
#   indels, ambiguous codons, QC numbers
#                         no field for them, so they are short warnings.
#   sample.synthetic      always False: a FASTA file cannot say otherwise.
#   modelScores           not in the type yet: our own model's prediction per
#                         drug (id, predictedFold, level), next to HIVDB's.

from __future__ import annotations

from typing import Any

from app.model import ModelSet, load_model
from app.pipeline.align import Alignment, align
from app.pipeline.fasta import FastaError, ParsedFasta, parse_fasta
from app.pipeline.mutations import MutationReport, call_mutations
from app.pipeline.qc import QCResult, run_qc
from app.pipeline.score import score_drugs
from app.pipeline.score_model import score_model
from app.pipeline.translate import Translation, translate
from app.reference import Reference, load_reference
from app.rules import RuleSet, load_rules

SCHEMA_VERSION = "1.0"
GENE = "RT"
ALIGNMENT_MODE = "semi-global"
AMBIGUITY_POLICY = "flag"
DELETED_CODON = "---"
UNSCORED_REASON = "Outside this project's scope. HIVdb scores it, we do not."


# A sequence that cannot be analysed. str(err) is the message for the user.
class AnalysisError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        # "parse", or the QC check that failed: "identity", "frameshift", "coverage", "stop".
        self.code = code
        self.message = message


# One codon per RT position, and the RT position of the first one.
def _rt_nucleotides(translation: Translation, alignment: Alignment) -> tuple[str, int]:
    codons = {c.number: c.bases for c in translation.codons}
    positions = [c for c in alignment.columns if not c.is_insertion]
    first = positions[0].position
    assert [c.position for c in positions] == list(range(first, first + len(positions)))
    bases = "".join(DELETED_CODON if c.is_deletion else codons[c.codon_index] for c in positions)
    return bases, first


def _warnings(parsed: ParsedFasta, alignment: Alignment, qc: QCResult, report: MutationReport) -> list[str]:
    first, last = qc.rt_range
    used = sum(1 for c in alignment.columns if not c.is_deletion) * 3
    warnings = list(parsed.warnings)
    if parsed.length_nt > used:
        warnings.append(f"Analysed RT {first}-{last}; {parsed.length_nt - used:,} nt outside it were trimmed.")
    warnings.append(
        f"QC passed: {qc.identity:.1%} identity to HXB2, "
        f"lowest {qc.worst_window:.0%} over 20 codons from RT {qc.worst_window_start}."
    )
    for indel in report.indels:
        if indel.kind == "insertion":
            warnings.append(f"Insertion after RT {indel.position} ({indel.notation}), not in the mutation list.")
        else:
            warnings.append(f"Deletion of RT {indel.position} ({indel.notation}), shown as {DELETED_CODON}.")
    for codon in report.ambiguous:
        warnings.append(f"Codon at RT {codon.position} ({codon.bases}) is too ambiguous to call; not scored.")
    return warnings


def analyze(
    fasta_text: str, reference: Reference | None = None, rules: RuleSet | None = None,
    model: ModelSet | None = None,
) -> dict[str, Any]:
    reference = reference or load_reference()
    rules = rules or load_rules()
    model = model or load_model()

    try:
        parsed = parse_fasta(fasta_text)
    except FastaError as err:
        raise AnalysisError("parse", str(err)) from None
    translation = translate(parsed.sequence)
    alignment = align(translation, reference)
    qc = run_qc(translation, alignment)
    if not qc.ok:
        raise AnalysisError(qc.check, qc.reason)
    report = call_mutations(translation, alignment)
    drugs = score_drugs(report, rules)
    model_scores = score_model(report, model)

    nucleotides, offset = _rt_nucleotides(translation, alignment)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "sample": {
            "id": parsed.id,
            "lengthNt": parsed.length_nt,
            "region": GENE,
            "codonRange": list(qc.rt_range),
            "ambiguousBases": parsed.ambiguous_count,
            "alignmentMode": ALIGNMENT_MODE,
            "ambiguityPolicy": AMBIGUITY_POLICY,
            "synthetic": False,
        },
        "ruleSet": {
            "name": rules.name,
            "version": rules.version,
            "provenance": f"hivdb-{rules.version}",
        },
        "sequence": {"nucleotides": nucleotides, "codonOffset": offset},
        "mutations": [
            {
                "id": m.notation,
                "gene": GENE,
                "position": m.position,
                "refAa": m.ref_aa,
                "altAa": "/".join(aa for aa in m.observed if aa != m.ref_aa),
                "codon": m.codon,
                "ntIndex": (m.position - offset) * 3,
            }
            for m in report.mutations
        ],
        "drugs": [
            {
                "id": d.id,
                "name": d.name,
                "drugClass": d.drug_class,
                "score": d.score,
                "level": d.level,
                "contributions": [{"mutationId": c.mutation_id, "penalty": c.penalty} for c in d.contributions],
            }
            for d in drugs
        ],
        "unsupportedDrugs": [
            {"id": u.id, "name": u.name, "drugClass": u.drug_class, "reason": UNSCORED_REASON}
            for u in rules.unscored
        ],
        "modelScores": [
            {"id": s.id, "predictedFold": round(s.fold, 2), "level": s.level} for s in model_scores
        ],
        "warnings": _warnings(parsed, alignment, qc, report),
    }
