/**
 * The one seam between this UI and the backend.
 *
 * To wire the backend, set `VITE_API_URL` (for example in `.env.local`:
 * `VITE_API_URL=http://localhost:8000`). The page only ever sees an
 * `AnalysisResponse`.
 *
 * Contract:   POST {VITE_API_URL}/analyze
 *             body    { "fasta": "<raw FASTA text>" }
 *             200     AnalysisResponse   (see src/domain/types.ts)
 *             4xx     { "detail": "<message the user can read>" }
 *
 * The backend decides what is valid (characters, mixed bases, length, QC) and
 * its `detail` is shown exactly as sent. The browser only checks what it must
 * before sending: something was given, it is text, and it is under the
 * backend's 1 MB limit.
 *
 * Without a backend, an empty input runs the bundled demo response (a saved
 * real backend result) and any pasted sequence is refused with a plain
 * statement that no backend is connected. The UI never fakes a result.
 */

import { demoResponse } from '../data/demo-response';
import type { AnalysisResponse } from '../domain/types';

const API_URL: string | undefined = import.meta.env.VITE_API_URL;

/** True once a backend is configured. The UI uses it for honest copy. */
export const hasBackend = Boolean(API_URL);

/** The backend refuses request bodies larger than this (backend/app/main.py). */
const MAX_BODY_BYTES = 1_000_000;

export type AnalyzeErrorKind = 'invalid-input' | 'no-backend' | 'server';

export class AnalyzeError extends Error {
  readonly kind: AnalyzeErrorKind;
  constructor(kind: AnalyzeErrorKind, message: string) {
    super(message);
    this.name = 'AnalyzeError';
    this.kind = kind;
  }
}

/**
 * The light checks done before sending. Everything else is the backend's call.
 * Throws an `invalid-input` AnalyzeError; returns nothing when the text may go.
 */
export function checkInput(text: string): void {
  if (text.trim().length === 0) {
    throw new AnalyzeError(
      'invalid-input',
      'No sequence found. Paste or upload a FASTA file.',
    );
  }
  // NUL or undecodable bytes mean a binary file was read as text.
  if (text.includes('\u0000') || text.includes('\uFFFD')) {
    throw new AnalyzeError(
      'invalid-input',
      'This does not look like a text file. Upload a FASTA file.',
    );
  }
  const bytes = new TextEncoder().encode(JSON.stringify({ fasta: text })).length;
  if (bytes > MAX_BODY_BYTES) {
    throw new AnalyzeError('invalid-input', 'File too large.');
  }
}

/** Small pause so the loading state is visible on the bundled demo path. */
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function analyze(
  fasta: string,
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  const empty = fasta.trim().length === 0;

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
  checkInput(fasta);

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
