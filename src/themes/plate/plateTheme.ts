/**
 * The "plate" theme: an anatomical-plate look.
 *
 * Palette (binding): white, ink, deep red, pink, light pink, hairline.
 * No blue, purple, cyan, teal or green anywhere. Every categorical colour,
 * data ramp, syntax colour and status role is repointed into that palette so
 * no component can leak a stock hue.
 *
 * Light mode only. A white-ground plate has no dark counterpart that is not a
 * different design.
 *
 * Shared roles beyond Astryx's own tokens (theme-local):
 *   --plate-wash-1 … --plate-wash-5      resistance wash ramp, light -> deep
 *   --plate-wash-on-1 … --plate-wash-on-5  readable text colour on each wash
 *   --plate-label-size / -tracking       the small caps label style
 * Read them through `src/themes/plate/wash.ts`, not by hand.
 *
 * Text types added to Text (use `<Text type="...">`):
 *   label   small letterspaced uppercase sans (also column heads)
 *   figure  lining tabular-figure sans for numbers in columns
 */
import {defineTheme} from '@astryxdesign/core/theme';
import {themePalette} from '@astryxdesign/core/palette';
import {neutralTheme} from '@astryxdesign/theme-neutral';

export const colorModes = ['light'];

/** The binding palette. Raw hex lives here and nowhere else in the app. */
const WHITE = '#FFFFFF';
const INK = '#1A1A1A';
const RED = '#A4161A';
const PINK = '#E85D75';
const LIGHT_PINK = '#F7C5CD';
const HAIRLINE = '#D8D2D2';

/** Warm greys derived from ink, for secondary text and control edges. */
const INK_SOFT = '#5C5252';
const INK_FAINT = '#8A7F7F';

/** Wash ramp: susceptible -> high-level, sampled from the approved reference.
 *  Step 1 is pure white (a swatch of it needs a hairline border to read);
 *  step 4 is the palette's pink and step 5 its deep red. */
const WASH = ['#FFFFFF', '#FBE3E7', '#F4A9B6', PINK, RED] as const;
// Step 4 (pink #E85D75) takes ink, not white: white on it is 3.4:1 and fails
// contrast. The reference screenshot also uses ink there. Only the deep red
// step takes white.
const WASH_ON = [INK, INK, INK, INK, WHITE] as const;

/** The status roles and categorical hues that Astryx would otherwise colour
 *  green, blue, teal and so on. All of them land in the red/pink family. */
const STRAY_HUES = [
  'blue',
  'cyan',
  'green',
  'purple',
  'teal',
  'orange',
  'yellow',
] as const;

const hueTokens: Record<string, string> = {};
for (const hue of STRAY_HUES) {
  hueTokens[`--color-background-${hue}`] = `${LIGHT_PINK}80`;
  hueTokens[`--color-border-${hue}`] = PINK;
  hueTokens[`--color-icon-${hue}`] = RED;
  hueTokens[`--color-text-${hue}`] = RED;
}

const dataTokens: Record<string, string> = {};
for (const hue of ['blue', 'shamrock', 'orange', 'purple', 'teal', 'yellow', 'pink', 'red']) {
  // Ramp: 5 darkest -> 1 lightest.
  dataTokens[`--color-data-${hue}-5`] = RED;
  dataTokens[`--color-data-${hue}-4`] = PINK;
  dataTokens[`--color-data-${hue}-3`] = '#F091A1';
  dataTokens[`--color-data-${hue}-2`] = LIGHT_PINK;
  dataTokens[`--color-data-${hue}-1`] = '#FCE9EC';
}
for (const hue of [
  'blue',
  'orange',
  'purple',
  'green',
  'pink',
  'cyan',
  'red',
  'teal',
  'brown',
  'indigo',
]) {
  dataTokens[`--color-data-categorical-${hue}`] =
    hue === 'pink' || hue === 'orange' || hue === 'cyan' ? PINK : RED;
}

export const plateTheme = defineTheme({
  name: 'plate',
  extends: neutralTheme,

  palette: themePalette({
    accent: RED,
    // A warm neutral seed, so text lifted on tinted parts stays warm, not blue-grey.
    neutral: INK_SOFT,
    // All four status seeds sit in the red/pink family.
    success: LIGHT_PINK,
    warning: PINK,
    danger: RED,
    info: PINK,
    recipe: 'astryx-oklch-v2',
  }),

  typography: {
    // 1.26 rather than 1.2: at 1.2 every adjacent role sat under a 1.25 step,
    // which reads as a flat hierarchy on a page this dense. Weight alone was
    // carrying the separation between headings and body.
    scale: {base: 15, ratio: 1.26},
    body: {
      family: 'Georgia',
      fallbacks: "'Times New Roman', serif",
      weight: 'normal',
    },
    heading: {
      family: 'Georgia',
      fallbacks: "'Times New Roman', serif",
      weight: 'bold',
    },
    // Georgia's figures are old-style. Anything numeric uses this face instead:
    // a sans with lining figures, set tabular by the `figure` text type.
    code: {
      family: 'IBM Plex Sans',
      fallbacks: "'Helvetica Neue', Arial, system-ui, sans-serif",
    },
  },

  // Square corners. Hairlines and whitespace divide the page, never boxes.
  radius: {base: 0, multiplier: 0},

  motion: {tempo: 1, character: 'crisp'},

  tokens: {
    '--color-accent': RED,
    '--color-on-accent': WHITE,
    '--color-accent-muted': `${LIGHT_PINK}99`,

    '--color-background-body': WHITE,
    '--color-background-surface': WHITE,
    '--color-background-card': WHITE,
    '--color-background-popover': WHITE,
    '--color-background-muted': `${LIGHT_PINK}33`,
    '--color-background-inverted': INK,
    '--color-background-error-inverted': RED,

    '--color-text-primary': INK,
    '--color-text-secondary': INK_SOFT,
    '--color-text-disabled': INK_FAINT,
    '--color-text-accent': RED,
    '--color-icon-primary': INK,
    '--color-icon-secondary': INK_SOFT,
    '--color-icon-disabled': INK_FAINT,
    '--color-icon-accent': RED,

    '--color-border': HAIRLINE,
    '--color-border-emphasized': HAIRLINE,
    '--color-border-control': INK_FAINT,
    '--color-skeleton': HAIRLINE,
    '--color-track': HAIRLINE,
    // Scrollbar thumb colour reads from this.
    '--color-neutral': `${PINK}80`,
    '--color-shadow': `${INK}1A`,
    '--color-overlay': `${INK}66`,
    '--color-overlay-hover': `${LIGHT_PINK}59`,
    '--color-overlay-pressed': `${LIGHT_PINK}99`,

    // Status: all four in the red/pink family. Text roles stay >= 4.5:1 on white.
    '--color-info': PINK,
    '--color-on-info': INK,
    '--color-info-muted': `${LIGHT_PINK}99`,
    '--color-on-info-muted': RED,
    '--color-text-info': RED,
    '--color-icon-info': RED,
    '--color-border-info': PINK,

    '--color-success': LIGHT_PINK,
    '--color-on-success': INK,
    '--color-success-muted': `${LIGHT_PINK}66`,
    '--color-on-success-muted': RED,
    '--color-text-success': RED,
    '--color-icon-success': RED,
    '--color-border-success': LIGHT_PINK,

    '--color-warning': PINK,
    '--color-on-warning': INK,
    '--color-warning-muted': `${PINK}33`,
    '--color-on-warning-muted': RED,
    '--color-text-warning': RED,
    '--color-icon-warning': RED,
    '--color-border-warning': PINK,

    '--color-error': RED,
    '--color-on-error': WHITE,
    '--color-error-muted': `${RED}26`,
    '--color-on-error-muted': RED,
    '--color-text-error': RED,
    '--color-icon-error': RED,
    '--color-border-error': RED,

    // Categorical colours: pink and red are the family; gray stays a warm grey.
    '--color-background-pink': `${LIGHT_PINK}99`,
    '--color-border-pink': PINK,
    '--color-icon-pink': PINK,
    '--color-text-pink': RED,
    '--color-background-red': `${RED}26`,
    '--color-border-red': RED,
    '--color-icon-red': RED,
    '--color-text-red': RED,
    '--color-background-gray': `${HAIRLINE}99`,
    '--color-border-gray': INK_FAINT,
    '--color-icon-gray': INK_SOFT,
    '--color-text-gray': INK,
    ...hueTokens,

    '--color-data-neutral': INK_FAINT,
    '--color-data-gray-5': INK,
    '--color-data-gray-4': INK_SOFT,
    '--color-data-gray-3': INK_FAINT,
    '--color-data-gray-2': HAIRLINE,
    '--color-data-gray-1': '#F4F1F1',
    ...dataTokens,

    // Code highlighting: red, pink and ink only.
    '--color-syntax-keyword': RED,
    '--color-syntax-string': INK_SOFT,
    '--color-syntax-comment': INK_FAINT,
    '--color-syntax-number': RED,
    '--color-syntax-function': INK,
    '--color-syntax-type': RED,
    '--color-syntax-operator': INK_SOFT,
    '--color-syntax-constant': RED,
    '--color-syntax-tag': RED,
    '--color-syntax-attribute': INK_SOFT,
    '--color-syntax-property': INK,
    '--color-syntax-added-marker': RED,
    '--color-syntax-removed-marker': RED,

    '--shadow-inset-hover': `inset 0px 0px 0px 2px ${LIGHT_PINK}`,
    '--shadow-inset-selected': `inset 0px 0px 0px 2px ${PINK}`,
    '--shadow-inset-success': `inset 0px 0px 0px 2px ${LIGHT_PINK}`,
    '--shadow-inset-warning': `inset 0px 0px 0px 2px ${PINK}80`,
    '--shadow-inset-error': `inset 0px 0px 0px 2px ${RED}80`,
    // No elevation on a plate; depth is carried by hairlines.
    '--shadow-low': 'none',
    '--shadow-med': `0px 2px 12px ${INK}1A`,
    '--shadow-high': `0px 8px 24px ${INK}26`,

    // Focus ring: deep red, square, clear of the element.
    '--focus-outline-color': RED,
    '--focus-outline-width': '2px',
    '--focus-outline-offset': '2px',

    '--border-width': '1px',
  },

  localTokens: {
    // Neutral's own blue status-fill role; pointed at the accent.
    '--astryx-theme-neutral-color-status-fill-accent': RED,
    '--plate-wash-1': WASH[0],
    '--plate-wash-2': WASH[1],
    '--plate-wash-3': WASH[2],
    '--plate-wash-4': WASH[3],
    '--plate-wash-5': WASH[4],
    '--plate-wash-on-1': WASH_ON[0],
    '--plate-wash-on-2': WASH_ON[1],
    '--plate-wash-on-3': WASH_ON[2],
    '--plate-wash-on-4': WASH_ON[3],
    '--plate-wash-on-5': WASH_ON[4],
    '--plate-label-size': '11px',
    '--plate-label-tracking': '0.12em',
  },

  components: {
    // Browser surfaces that belong to no design system: selection, underline
    // offset and numerals, drawn from the palette.
    layout: {
      base: {
        '::selection': {backgroundColor: LIGHT_PINK, color: INK},
        textUnderlineOffset: '0.2em',
      },
    },
    link: {
      base: {
        textDecorationThickness: '1px',
        textUnderlineOffset: '0.2em',
      },
    },
    text: {
      // Small letterspaced uppercase sans: labels and column heads.
      'type:label': {
        fontFamily: 'var(--font-family-code)',
        fontSize: 'var(--plate-label-size)',
        letterSpacing: 'var(--plate-label-tracking)',
        textTransform: 'uppercase',
        fontWeight: 'var(--font-weight-semibold)',
        lineHeight: '1.4',
      },
      // Numbers in a column: lining, tabular, sans.
      'type:figure': {
        fontFamily: 'var(--font-family-code)',
        fontVariantNumeric: 'lining-nums tabular-nums',
        fontFeatureSettings: '"lnum" 1, "tnum" 1',
      },
    },
    // Toolbar and action buttons: small letterspaced uppercase sans, hairline
    // edge, square corners (radius is zero theme-wide).
    button: {
      base: {
        fontFamily: 'var(--font-family-code)',
        fontSize: '12px',
        letterSpacing: '0.1em',
        textTransform: 'uppercase',
        fontWeight: 'var(--font-weight-medium)',
      },
      // Outlined: white field, hairline edge, ink text.
      'variant:secondary': {
        backgroundColor: 'var(--color-background-body)',
        color: 'var(--color-text-primary)',
        boxShadow: 'inset 0 0 0 1px var(--color-text-primary)',
      },
    },
    'table-header-cell': {
      base: {
        fontFamily: 'var(--font-family-code)',
        fontSize: 'var(--plate-label-size)',
        letterSpacing: 'var(--plate-label-tracking)',
        textTransform: 'uppercase',
        fontWeight: 'var(--font-weight-semibold)',
      },
    },
    'table-cell': {
      base: {fontVariantNumeric: 'tabular-nums'},
    },
  },
});
