/**
 * The one seam between this UI and the backend.
 *
 * To wire the backend, set `VITE_API_URL` (for example in `.env.local`:
 * `VITE_API_URL=http://localhost:8000`). Nothing else in the UI changes: the
 * request below is already written, and the page only ever sees an
 * `AnalysisResponse`.
 *
 * Contract:   POST {VITE_API_URL}/analyze
 *             body    { "fasta": "<raw FASTA text>" }
 *             200     AnalysisResponse   (see src/domain/types.ts)
 *             4xx     { "detail": "<message the user can read>" }
 *
 * Until a backend exists, an empty input runs the bundled demo sample, and a
 * pasted sequence is validated here and then refused with a plain statement
 * that no backend is connected. The UI never fakes a result for input it
 * cannot actually analyse.
 */

import { demoResponse } from '../data/demo-response';
import type { AnalysisResponse } from '../domain/types';

const API_URL: string | undefined = import.meta.env.VITE_API_URL;

/** True once a backend is configured. The UI uses it for honest copy. */
export const hasBackend = Boolean(API_URL);

/** The shortest read that can cover any RT codons worth scoring. */
const MIN_NT = 300;

export type AnalyzeErrorKind = 'invalid-input' | 'no-backend' | 'server';

export class AnalyzeError extends Error {
  readonly kind: AnalyzeErrorKind;
  constructor(kind: AnalyzeErrorKind, message: string) {
    super(message);
    this.name = 'AnalyzeError';
    this.kind = kind;
  }
}

export interface ParsedFasta {
  id: string;
  sequence: string;
}

/**
 * Validate FASTA text the way the backend will, so a mistake is caught before
 * a round trip. The rules mirror the project's stated policy: one record, plain
 * nucleotides, and mixed bases rejected rather than guessed.
 */
export function parseFasta(text: string): ParsedFasta {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  const headers = lines.filter((l) => l.startsWith('>'));
  if (headers.length > 1) {
    throw new AnalyzeError(
      'invalid-input',
      `Found ${headers.length} sequences. Paste one sequence at a time.`,
    );
  }

  const id = headers[0]?.slice(1).trim().split(/\s+/)[0] || 'pasted_sequence';
  const sequence = lines
    .filter((l) => !l.startsWith('>'))
    .join('')
    .toUpperCase();

  if (sequence.length === 0) {
    throw new AnalyzeError(
      'invalid-input',
      'No sequence found. Paste FASTA text or choose a FASTA file.',
    );
  }

  const bad = sequence.search(/[^ACGTRYKMSWBDHVN]/);
  if (bad !== -1) {
    throw new AnalyzeError(
      'invalid-input',
      `"${sequence[bad]}" at position ${bad + 1} is not a nucleotide. Expected A, C, G or T.`,
    );
  }

  const mixed = sequence.replace(/[ACGT]/g, '').length;
  if (mixed > 0) {
    throw new AnalyzeError(
      'invalid-input',
      `${mixed} mixed or ambiguous base${mixed === 1 ? '' : 's'} (such as R, Y or N). ` +
        'This tool rejects mixed bases rather than guessing them.',
    );
  }

  if (sequence.length < MIN_NT) {
    throw new AnalyzeError(
      'invalid-input',
      `Only ${sequence.length} nt. At least ${MIN_NT} nt is needed to cover the RT region.`,
    );
  }

  return { id, sequence };
}

/** Small pause so the loading state is visible on the bundled demo path. */
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function analyze(
  fasta: string,
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  const empty = fasta.trim().length === 0;

  // Validate first, in every mode, so errors read the same either way.
  if (!empty) parseFasta(fasta);

  if (!API_URL) {
    if (empty) {
      await wait(350);
      return demoResponse;
    }
    throw new AnalyzeError(
      'no-backend',
      'No backend is connected yet, so only the built-in demo sample can be analysed. ' +
        'Clear the box and press Analyze to run it.',
    );
  }

  // With a backend there is no demo shortcut: an empty box is just empty.
  if (empty) parseFasta(fasta);

  let res: Response;
  try {
    res = await fetch(`${API_URL}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fasta }),
      signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e;
    throw new AnalyzeError(
      'server',
      `Could not reach the analysis server at ${API_URL}. Is it running?`,
    );
  }

  if (!res.ok) {
    let detail = `The server returned ${res.status}.`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === 'string') detail = body.detail;
    } catch {
      /* keep the status line */
    }
    throw new AnalyzeError(res.status < 500 ? 'invalid-input' : 'server', detail);
  }

  const json: unknown = await res.json();
  if (!isAnalysisResponse(json)) {
    throw new AnalyzeError(
      'server',
      'The server replied, but not in the expected shape (see src/domain/types.ts).',
    );
  }
  return json;
}

/** Shallow shape check: enough to stop a wrong reply from crashing the page. */
function isAnalysisResponse(v: unknown): v is AnalysisResponse {
  if (typeof v !== 'object' || v === null) return false;
  const o = v as Record<string, unknown>;
  return (
    typeof o.schemaVersion === 'string' &&
    typeof o.sample === 'object' &&
    typeof o.ruleSet === 'object' &&
    typeof o.sequence === 'object' &&
    Array.isArray(o.mutations) &&
    Array.isArray(o.drugs) &&
    Array.isArray(o.unsupportedDrugs) &&
    Array.isArray(o.warnings)
  );
}
