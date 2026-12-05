/**
 * Our own experimental model: reading it out of a response, and its held-out
 * evaluation from the backend.
 *
 *   GET {VITE_API_URL}/model-eval   200  ModelEvaluation (backend/data/model_eval.json)
 *
 * Everything here fails quietly to `null`: the model is an extra beside
 * HIVdb, so a missing backend or an older response hides the model parts
 * rather than showing an error.
 */

import type {
  AnalysisResponse,
  ModelDrugEvaluation,
  ModelEvaluation,
  ModelScore,
} from '../domain/types';
import { RESISTANCE_LEVELS } from '../themes/plate/wash';

const API_URL: string | undefined = import.meta.env.VITE_API_URL;

function isModelScore(v: unknown): v is ModelScore {
  if (typeof v !== 'object' || v === null) return false;
  const o = v as Record<string, unknown>;
  return (
    typeof o.id === 'string' &&
    typeof o.predictedFold === 'number' &&
    RESISTANCE_LEVELS.includes(o.level as ModelScore['level'])
  );
}

/** The model's scores by drug id, or null when the response has none. */
export function modelScoresById(
  data: AnalysisResponse,
): Map<string, ModelScore> | null {
  const scores = data.modelScores;
  if (!Array.isArray(scores) || scores.length === 0 || !scores.every(isModelScore)) {
    return null;
  }
  return new Map(scores.map((s) => [s.id, s]));
}

/** A drug with its own evaluation (not an alias such as FTC = 3TC). */
export function isEvaluated(
  d: ModelEvaluation['drugs'][number],
): d is ModelDrugEvaluation {
  return 'confusion' in d;
}

function isModelEvaluation(v: unknown): v is ModelEvaluation {
  if (typeof v !== 'object' || v === null) return false;
  const o = v as Record<string, unknown>;
  return (
    typeof o.version === 'string' &&
    Array.isArray(o.drugs) &&
    o.drugs.every(
      (d) =>
        typeof d === 'object' &&
        d !== null &&
        typeof d.id === 'string' &&
        (typeof d.sameAs === 'string' ||
          (typeof d.spearman === 'object' &&
            typeof d.levelAgreement === 'object' &&
            Array.isArray(d.confusion?.counts))),
    )
  );
}

/** The held-out evaluation, or null without a backend or on any failure. */
export async function fetchModelEvaluation(
  signal?: AbortSignal,
): Promise<ModelEvaluation | null> {
  if (!API_URL) return null;
  try {
    const res = await fetch(`${API_URL}/model-eval`, { signal });
    if (!res.ok) return null;
    const json: unknown = await res.json();
    return isModelEvaluation(json) ? json : null;
  } catch {
    return null;
  }
}
