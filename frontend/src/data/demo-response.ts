/**
 * The result the page opens with, before anything has been analysed, and the
 * one an empty box runs when no backend is configured.
 *
 * It is the real backend's response for its patient_001 sample (HXB2 PR + RT
 * codons 1-240 with Y181C and M184V), saved as JSON. Nothing is scored in the
 * browser. To regenerate it, from backend/:
 *
 *   .venv\Scripts\python -c "import json; from app.pipeline.analyze import analyze; print(json.dumps(analyze(open('samples/altered/K03455_patient_001.fasta').read()), indent=2))" > ../frontend/src/data/demo-response.json
 *
 * patient_001 is the HXB2 reference edited at two codons, not a sequenced
 * sample, so it is marked synthetic here (the backend cannot know that).
 */

import type { AnalysisResponse } from '../domain/types';
import snapshot from './demo-response.json';

export const demoResponse: AnalysisResponse = {
  ...(snapshot as unknown as AnalysisResponse),
  sample: { ...(snapshot.sample as AnalysisResponse['sample']), synthetic: true },
};
