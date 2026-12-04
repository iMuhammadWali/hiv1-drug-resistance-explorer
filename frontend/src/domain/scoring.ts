/**
 * Pure scoring, mirroring what the FastAPI backend does.
 *
 * The frontend does not need this to display a server response — the server
 * sends scores and levels already. It exists so the demo response is derived
 * from `rules.json` rather than hardcoded beside it: edit a penalty in the
 * rules file and the demo moves with it. That is the whole point of keeping
 * the drug list as data, and it keeps the two implementations honest about
 * agreeing.
 */

import type {
  Contribution,
  DrugResult,
  ResistanceLevel,
  RuleSet,
} from './types';

/**
 * Highest threshold whose minimum the score reaches.
 *
 * Thresholds are read from the rule set, not inlined, so pinning a different
 * HIVdb algorithm version cannot leave stale cutoffs in the code.
 */
export function levelFor(
  score: number,
  thresholds: RuleSet['thresholds'],
): ResistanceLevel {
  const ordered = [...thresholds].sort((a, b) => a.min - b.min);
  let level: ResistanceLevel = ordered[0]?.level ?? 'susceptible';
  for (const t of ordered) {
    if (score >= t.min) level = t.level;
  }
  return level;
}

/**
 * Sum every detected mutation's penalty against every supported drug.
 *
 * Additive scoring is the core of the HIVdb method: a drug's score is the sum
 * of the penalties of all mutations present, so two mutations can stack on one
 * drug. Contributions are kept alongside the total so the report and the
 * figure can show *why* a drug scored what it did, rather than asserting it.
 */
export function scoreDrugs(
  ruleSet: RuleSet,
  detectedMutationIds: readonly string[],
): DrugResult[] {
  const detected = new Set(detectedMutationIds);
  const applicable = ruleSet.rules.filter((r) => detected.has(r.mutation));

  return ruleSet.drugs.map((drug) => {
    const contributions: Contribution[] = applicable
      .filter((rule) => rule.penalties[drug.id] !== undefined)
      .map((rule) => ({
        mutationId: rule.mutation,
        penalty: rule.penalties[drug.id],
      }))
      // A zero penalty is a real HIVdb statement ("this mutation does not
      // penalise this drug"), not an absence. Keep it out of the displayed
      // drivers, but only after it has been counted.
      .filter((c) => c.penalty !== 0);

    const score = contributions.reduce((sum, c) => sum + c.penalty, 0);

    return {
      id: drug.id,
      name: drug.name,
      drugClass: drug.drugClass,
      score,
      level: levelFor(score, ruleSet.thresholds),
      contributions,
    };
  });
}

/** Human-readable label for a level. Used by the table, key and report. */
export const LEVEL_LABEL: Record<ResistanceLevel, string> = {
  susceptible: 'Susceptible',
  'potential-low': 'Potential low-level',
  low: 'Low-level',
  intermediate: 'Intermediate',
  high: 'High-level',
};

/** Level order, least to most resistant. Drives wash intensity and the range bar. */
export const LEVEL_ORDER: ResistanceLevel[] = [
  'susceptible',
  'potential-low',
  'low',
  'intermediate',
  'high',
];

/**
 * Upper bound of the reference-range scale.
 *
 * The top HIVdb band is open-ended (>=60), so the bar needs a drawn ceiling.
 * 80 leaves the high-level band a readable width instead of collapsing it to
 * a hairline at the right edge.
 */
export const SCALE_MAX = 80;
