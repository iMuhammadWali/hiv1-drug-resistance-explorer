/**
 * Resistance level as wash intensity.
 *
 * One ramp, read by the drug table, the figure and the key, so a level is the
 * same red everywhere. The ramp runs light to deep, the way an atlas plate
 * uses a deeper wash for more of the thing:
 *
 *   susceptible -> potential-low -> low -> intermediate -> high
 *
 * The values live in the theme as `--plate-wash-1 … 5` (fill) and
 * `--plate-wash-on-1 … 5` (text that stays readable on that fill). This module
 * only names them. Susceptible (step 1) is pure white: draw a hairline border
 * round any swatch of it, or it vanishes into the page. Fills are CSS `var()` strings: pass them to a component's
 * colour prop, an SVG `style={{fill}}`, or a `fill` attribute.
 */
import type {ResistanceLevel} from '../../domain/types';

/** Least to most resistant. Same order as the `ResistanceLevel` union. */
export const RESISTANCE_LEVELS: readonly ResistanceLevel[] = [
  'susceptible',
  'potential-low',
  'low',
  'intermediate',
  'high',
];

export const LEVEL_LABEL: Record<ResistanceLevel, string> = {
  susceptible: 'Susceptible',
  'potential-low': 'Potential low-level',
  low: 'Low-level',
  intermediate: 'Intermediate',
  high: 'High-level',
};

export type WashStep = 1 | 2 | 3 | 4 | 5;

export interface Wash {
  level: ResistanceLevel;
  /** 1 (lightest) to 5 (deepest). */
  step: WashStep;
  /** Human label, e.g. "Potential low-level". */
  label: string;
  /** CSS `var(--plate-wash-n)`: the field colour. */
  fill: string;
  /** CSS `var(--plate-wash-on-n)`: readable text or mark colour on `fill`. */
  onFill: string;
}

function build(level: ResistanceLevel, index: number): Wash {
  const step = (index + 1) as WashStep;
  return {
    level,
    step,
    label: LEVEL_LABEL[level],
    fill: `var(--plate-wash-${step})`,
    onFill: `var(--plate-wash-on-${step})`,
  };
}

/** The whole ramp, light to deep. Use it to draw the key / reference bands. */
export const WASH_RAMP: readonly Wash[] = RESISTANCE_LEVELS.map(build);

const BY_LEVEL = Object.fromEntries(
  WASH_RAMP.map(w => [w.level, w]),
) as Record<ResistanceLevel, Wash>;

/** The wash for one resistance level. */
export function wash(level: ResistanceLevel): Wash {
  return BY_LEVEL[level];
}
