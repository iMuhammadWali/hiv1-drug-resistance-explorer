/**
 * The analysis contract.
 *
 * This is the exact shape the FastAPI backend returns from `POST /analyze`
 * (backend/app/pipeline/analyze.py). The page opens on
 * `src/data/demo-response.ts`, a saved backend response of the same shape.
 *
 * Nothing in here is computed in the browser. Scores, levels and
 * contributions all arrive from the server.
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
  /**
   * Our own experimental model, one entry per drug. Optional: older
   * responses do not have it, and the UI then hides every model part.
   * HIVdb (`drugs`) stays the reference result.
   */
  modelScores?: ModelScore[];
  /** Non-fatal notes: trimmed overhang, ambiguity found, coverage gaps. */
  warnings: string[];
}

/**
 * Our own model's prediction for one drug (backend/app/pipeline/score_model.py):
 * a linear model on Stanford's genotype-phenotype data predicting fold change
 * in susceptibility, cut into the same five levels as HIVdb.
 */
export interface ModelScore {
  id: string;
  /** Predicted fold change against wild type. */
  predictedFold: number;
  level: ResistanceLevel;
}

/** One drug in `GET /model-eval` (backend/data/model_eval.json), held-out isolates only. */
export interface ModelDrugEvaluation {
  id: string;
  /** Held-out isolates. */
  test: number;
  /** Rank correlation with the measured fold: our prediction, HIVdb's score. */
  spearman: {ours: number; hivdb: number};
  r2: {ours: number; hivdb: number};
  /** Share of isolates where our level equals HIVdb's, or is at most one level off. */
  levelAgreement: {exact: number; withinOne: number};
  confusion: {
    rows: 'hivdb';
    columns: 'ours';
    levels: ResistanceLevel[];
    /** counts[hivdbLevel][ourLevel], in `levels` order. */
    counts: number[][];
  };
  /** Share of held-out isolates at the assay's fold cap. */
  atFoldCap: number;
}

/** A drug that reuses another drug's model (FTC uses 3TC). */
export interface ModelDrugAlias {
  id: string;
  sameAs: string;
}

export interface ModelEvaluation {
  version: string;
  trained: string;
  split: string;
  drugs: (ModelDrugEvaluation | ModelDrugAlias)[];
}
