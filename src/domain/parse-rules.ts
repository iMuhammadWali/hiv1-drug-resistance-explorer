/**
 * Runtime validation for `rules.json`.
 *
 * Why this exists rather than a type cast:
 *
 * `rules.json` is the one file a human hand-edits — transcribing penalty
 * values out of the published Stanford HIVdb tables. A typo there (a penalty
 * written as a string, a drug id that matches nothing, a missing threshold)
 * would otherwise flow straight into a displayed resistance level. Silently
 * wrong numbers are the worst failure mode this tool has: a report that looks
 * authoritative and is not. So the rule set is validated when it loads, and a
 * bad rule set throws instead of rendering.
 *
 * It also removes the need to cast the JSON import. TypeScript infers a
 * per-rule union for `penalties` (the NRTI rules and NNRTI rules carry
 * different drug keys), which does not overlap `Record<string, number>` well
 * enough for a direct assertion. Validating narrows `unknown` honestly rather
 * than asserting over the mismatch.
 */

import type { ResistanceLevel, RuleSet } from './types';

const LEVELS: readonly ResistanceLevel[] = [
  'susceptible',
  'potential-low',
  'low',
  'intermediate',
  'high',
];

const DRUG_CLASSES = ['NRTI', 'NNRTI'] as const;

class RuleSetError extends Error {
  constructor(path: string, problem: string) {
    super(`rules.json: ${path} ${problem}`);
    this.name = 'RuleSetError';
  }
}

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

function str(v: unknown, path: string): string {
  if (typeof v !== 'string' || v.length === 0) {
    throw new RuleSetError(path, 'must be a non-empty string');
  }
  return v;
}

function num(v: unknown, path: string): number {
  if (typeof v !== 'number' || !Number.isFinite(v)) {
    throw new RuleSetError(path, 'must be a finite number');
  }
  return v;
}

function arr(v: unknown, path: string): unknown[] {
  if (!Array.isArray(v)) throw new RuleSetError(path, 'must be an array');
  return v;
}

/**
 * Validate an untyped value as a rule set.
 *
 * Throws `RuleSetError` naming the exact path that is wrong, so a
 * transcription mistake points at the line that caused it.
 */
export function parseRuleSet(value: unknown): RuleSet {
  if (!isRecord(value)) throw new RuleSetError('root', 'must be an object');

  const name = str(value.name, 'name');
  const version = str(value.version, 'version');

  const provenanceRaw = str(value.provenance, 'provenance');
  if (provenanceRaw !== 'placeholder' && !provenanceRaw.startsWith('hivdb-')) {
    throw new RuleSetError(
      'provenance',
      "must be 'placeholder' or 'hivdb-<version>'",
    );
  }
  const provenance = provenanceRaw as RuleSet['provenance'];

  /* ---- thresholds ---- */
  const thresholds = arr(value.thresholds, 'thresholds').map((t, i) => {
    const path = `thresholds[${i}]`;
    if (!isRecord(t)) throw new RuleSetError(path, 'must be an object');
    const level = str(t.level, `${path}.level`) as ResistanceLevel;
    if (!LEVELS.includes(level)) {
      throw new RuleSetError(
        `${path}.level`,
        `must be one of ${LEVELS.join(', ')}`,
      );
    }
    return { level, min: num(t.min, `${path}.min`) };
  });

  for (const level of LEVELS) {
    if (!thresholds.some((t) => t.level === level)) {
      throw new RuleSetError('thresholds', `is missing the '${level}' band`);
    }
  }

  /* ---- drugs ---- */
  const drugs = arr(value.drugs, 'drugs').map((d, i) => {
    const path = `drugs[${i}]`;
    if (!isRecord(d)) throw new RuleSetError(path, 'must be an object');
    const drugClass = str(d.drugClass, `${path}.drugClass`);
    if (!DRUG_CLASSES.includes(drugClass as (typeof DRUG_CLASSES)[number])) {
      throw new RuleSetError(
        `${path}.drugClass`,
        `must be one of ${DRUG_CLASSES.join(', ')}`,
      );
    }
    return {
      id: str(d.id, `${path}.id`),
      name: str(d.name, `${path}.name`),
      drugClass: drugClass as (typeof DRUG_CLASSES)[number],
    };
  });

  if (drugs.length === 0) {
    throw new RuleSetError('drugs', 'must list at least one drug');
  }
  const drugIds = new Set(drugs.map((d) => d.id));
  if (drugIds.size !== drugs.length) {
    throw new RuleSetError('drugs', 'contains a duplicate drug id');
  }

  /* ---- rules ---- */
  const rules = arr(value.rules, 'rules').map((r, i) => {
    const path = `rules[${i}]`;
    if (!isRecord(r)) throw new RuleSetError(path, 'must be an object');

    const gene = str(r.gene, `${path}.gene`);
    if (gene !== 'RT') {
      throw new RuleSetError(
        `${path}.gene`,
        "must be 'RT' — no other gene pipeline is implemented",
      );
    }

    const penaltiesRaw = r.penalties;
    if (!isRecord(penaltiesRaw)) {
      throw new RuleSetError(`${path}.penalties`, 'must be an object');
    }
    const penalties: Record<string, number> = {};
    for (const [drugId, penalty] of Object.entries(penaltiesRaw)) {
      // A penalty against a drug the rule set does not list is almost always
      // a typo, and would otherwise be silently ignored by the scorer.
      if (!drugIds.has(drugId)) {
        throw new RuleSetError(
          `${path}.penalties.${drugId}`,
          'names a drug that is not in `drugs`',
        );
      }
      penalties[drugId] = num(penalty, `${path}.penalties.${drugId}`);
    }

    return {
      mutation: str(r.mutation, `${path}.mutation`),
      gene: 'RT' as const,
      penalties,
      ...(r.note === undefined
        ? {}
        : { note: str(r.note, `${path}.note`) }),
    };
  });

  const mutationIds = new Set(rules.map((r) => r.mutation));
  if (mutationIds.size !== rules.length) {
    throw new RuleSetError('rules', 'contains a duplicate mutation');
  }

  /* ---- unsupported drugs ---- */
  const unsupportedDrugs = arr(
    value.unsupportedDrugs,
    'unsupportedDrugs',
  ).map((u, i) => {
    const path = `unsupportedDrugs[${i}]`;
    if (!isRecord(u)) throw new RuleSetError(path, 'must be an object');
    const id = str(u.id, `${path}.id`);
    // The proposal commits to marking unsupported drugs rather than inferring
    // them, so a drug cannot be both scored and unsupported.
    if (drugIds.has(id)) {
      throw new RuleSetError(`${path}.id`, 'is also listed as a scored drug');
    }
    return {
      id,
      name: str(u.name, `${path}.name`),
      drugClass: str(u.drugClass, `${path}.drugClass`),
      reason: str(u.reason, `${path}.reason`),
    };
  });

  return {
    name,
    version,
    provenance,
    thresholds,
    drugs,
    rules,
    unsupportedDrugs,
  };
}
