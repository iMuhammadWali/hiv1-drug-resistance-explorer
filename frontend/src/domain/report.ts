/**
 * What the printed report says, worked out from an AnalysisResponse.
 * Pure functions; the layout is components/LabReport.tsx.
 *
 * Indels, ambiguous codons and the QC figures have no fields of their own in
 * the response: the backend reports them as warning sentences
 * (backend/app/pipeline/analyze.py, `_warnings`). They are read back here with
 * patterns that match those sentences exactly; a sentence that does not match
 * stays in the report's general notes, so nothing is ever dropped.
 */

import type {AnalysisResponse, DrugResult, ResistanceLevel} from './types';

/** HIVdb's global range, score to level (HIVDB 10.2 GLOBALRANGE). */
export const SCORE_RANGES =
  '<10 susceptible, 10–14 potential low-level, 15–29 low-level, 30–59 intermediate, ≥60 high-level';

export const LEVEL_TEXT: Record<ResistanceLevel, string> = {
  susceptible: 'Susceptible',
  'potential-low': 'Potential low-level',
  low: 'Low-level',
  intermediate: 'Intermediate',
  high: 'High-level',
};

/** Short flag for anything not susceptible; empty for susceptible. */
export const LEVEL_FLAG: Record<ResistanceLevel, string> = {
  susceptible: '',
  'potential-low': 'PL',
  low: 'L',
  intermediate: 'I',
  high: 'H',
};

export type ChangeKind = 'Substitution' | 'Mixture' | 'Insertion' | 'Deletion' | 'Ambiguous';

export interface ReportChange {
  position: number;
  /** 'M184V', 'K20[K/R]', '69_70insS', '67del', or '—' for an uncallable codon. */
  change: string;
  /** Observed codon; '—' when the response does not carry it. */
  codon: string;
  kind: ChangeKind;
  /** Whether it can count towards a score. */
  scored: boolean;
}

const INSERTION = /^Insertion after RT (\d+) \(([^)]+)\), not in the mutation list\.$/;
const DELETION = /^Deletion of RT (\d+) \(([^)]+)\), shown as (\S+)\.$/;
const AMBIGUOUS = /^Codon at RT (\d+) \(([^)]+)\) is too ambiguous to call; not scored\.$/;
const QC = /^QC passed: (.+)$/;

export interface ReportContent {
  changes: ReportChange[];
  /** The QC sentence after 'QC passed: ', or null when the response has none. */
  qcDetail: string | null;
  /** Every warning not shown elsewhere in the report. */
  notes: string[];
}

export function reportContent(data: AnalysisResponse): ReportContent {
  const changes: ReportChange[] = data.mutations.map(m => ({
    position: m.position,
    change: m.id,
    codon: m.codon,
    kind: m.id.includes('[') ? 'Mixture' : 'Substitution',
    scored: true,
  }));
  const notes: string[] = [];
  let qcDetail: string | null = null;

  for (const warning of data.warnings) {
    let match: RegExpMatchArray | null;
    if ((match = warning.match(INSERTION))) {
      changes.push({position: Number(match[1]), change: match[2], codon: '—', kind: 'Insertion', scored: true});
    } else if ((match = warning.match(DELETION))) {
      changes.push({position: Number(match[1]), change: match[2], codon: match[3], kind: 'Deletion', scored: true});
    } else if ((match = warning.match(AMBIGUOUS))) {
      changes.push({position: Number(match[1]), change: '—', codon: match[2], kind: 'Ambiguous', scored: false});
    } else if ((match = warning.match(QC))) {
      qcDetail = match[1];
    } else {
      notes.push(warning);
    }
  }
  changes.sort((a, b) => a.position - b.position);
  return {changes, qcDetail, notes};
}

const signed = (n: number) => `${n > 0 ? '+' : ''}${n}`;

/** 'M184V (+60); D67N + K70R + K219W (+10)', or null when nothing scores. */
export function contributionText(drug: DrugResult): string | null {
  if (drug.contributions.length === 0) return null;
  return drug.contributions.map(c => `${c.mutationId} (${signed(c.penalty)})`).join('; ');
}

/** `58×`, `7.7×`, `0.37×`. */
export function formatFold(fold: number): string {
  return `${fold >= 10 ? fold.toFixed(0) : fold >= 1 ? fold.toFixed(1) : fold.toFixed(2)}×`;
}
