/**
 * The analysis contract.
 *
 * This is the exact shape the FastAPI backend will return from
 * `POST /analyze`. The frontend reads `src/data/demo-response.ts`, which is
 * typed against these interfaces, so swapping hardcoded data for a real call
 * is one `fetch` and no component changes.
 *
 * Nothing in here is computed in the browser. Scores, levels and
 * contributions all arrive from the server; `scoring.ts` mirrors the server's
 * threshold logic only so the UI can label a score without a round trip.
 */

/** HIVdb resistance categories, least to most resistant. */
export type ResistanceLevel =
  | 'susceptible'
  | 'potential-low'
  | 'low'
  | 'intermediate'
  | 'high';

export type DrugClass = 'NRTI' | 'NNRTI';

/** Which alignment strategy produced the mutation calls. */
export type AlignmentMode = 'local' | 'semi-global';

/** How a mixed/ambiguous base position was handled. */
export type AmbiguityPolicy = 'reject' | 'flag' | 'resolve';

export interface SampleInfo {
  /** Opaque sample label. Never a patient identifier. */
  id: string;
  /** Length of the submitted nucleotide sequence. */
  lengthNt: number;
  /** Gene region the analysis covers. */
  region: 'RT';
  /** Inclusive codon range analysed, in RT coordinates. */
  codonRange: [number, number];
  /** Count of IUPAC ambiguity codes (R, Y, N, …) found in the input. */
  ambiguousBases: number;
  alignmentMode: AlignmentMode;
  ambiguityPolicy: AmbiguityPolicy;
  /** True when this sequence was generated for the demo, not sequenced. */
  synthetic: boolean;
}

export interface RuleSetInfo {
  name: string;
  version: string;
  /**
   * Where the penalty values came from.
   *
   * `'placeholder'` means they have NOT been transcribed from the Stanford
   * HIVdb tables yet. The UI prints this word, so a demo can never silently
   * pass off placeholder numbers as published ones.
   */
  provenance: 'placeholder' | `hivdb-${string}`;
}

export interface Mutation {
  /** Conventional notation, e.g. `M184V`. */
  id: string;
  gene: 'RT';
  /** Codon position in the reference protein. */
  position: number;
  /** Reference amino acid, single letter. */
  refAa: string;
  /** Observed amino acid, single letter. */
  altAa: string;
  /** Observed codon that produced `altAa`. */
  codon: string;
  /** 0-based offset of that codon's first base in `sequence.nucleotides`. */
  ntIndex: number;
}

/** One mutation's penalty against one drug. */
export interface Contribution {
  mutationId: string;
  penalty: number;
}

export interface DrugResult {
  id: string;
  name: string;
  drugClass: DrugClass;
  /** Sum of `contributions`. */
  score: number;
  level: ResistanceLevel;
  /** Empty when no detected mutation penalises this drug. */
  contributions: Contribution[];
}

/**
 * A drug the rule set deliberately does not cover. Rendered as unsupported
 * in the UI and never scored — the proposal commits to marking these rather
 * than inferring them.
 */
export interface UnsupportedDrug {
  id: string;
  name: string;
  drugClass: string;
  reason: string;
}

export interface SequenceView {
  /** The aligned nucleotide sequence, after trimming overhang. */
  nucleotides: string;
  /** RT codon number of the first full codon in `nucleotides`. */
  codonOffset: number;
}

export interface AnalysisResponse {
  schemaVersion: string;
  sample: SampleInfo;
  ruleSet: RuleSetInfo;
  sequence: SequenceView;
  mutations: Mutation[];
  drugs: DrugResult[];
  unsupportedDrugs: UnsupportedDrug[];
  /** Non-fatal notes: trimmed overhang, ambiguity found, coverage gaps. */
  warnings: string[];
}

/* -------------------------------------------------------------------------- */
/*  Rule set file                                                             */
/* -------------------------------------------------------------------------- */

/** Shape of `rules.json`. The scorer iterates over this, never a hardcoded list. */
export interface RuleSet {
  name: string;
  version: string;
  provenance: RuleSetInfo['provenance'];
  thresholds: { level: ResistanceLevel; min: number }[];
  drugs: { id: string; name: string; drugClass: DrugClass }[];
  rules: {
    mutation: string;
    gene: 'RT';
    /** Penalty per drug id. A drug absent from this map scores 0. */
    penalties: Record<string, number>;
    note?: string;
  }[];
  unsupportedDrugs: UnsupportedDrug[];
}
