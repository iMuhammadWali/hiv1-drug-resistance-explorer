import type {ReactNode} from 'react';

import {Text} from '@astryxdesign/core/Text';

/**
 * The plate's small label: letterspaced uppercase sans, 11px, .12em.
 * Use it for every field label and column head instead of restyling Text.
 * (The style itself lives in the theme as the `label` text type.)
 */
export function Label({
  children,
  color = 'secondary',
}: {
  children: ReactNode;
  color?: 'primary' | 'secondary' | 'accent';
}) {
  return (
    <Text type="label" color={color}>
      {children}
    </Text>
  );
}

/**
 * A number in a column. Georgia's figures are old-style and ragged, so
 * numbers are set in the data sans with lining, tabular figures. Use this for
 * scores, counts, codon positions: anything that lines up.
 */
export function Figure({
  children,
  weight,
  color,
}: {
  children: ReactNode;
  weight?: 'normal' | 'medium' | 'semibold' | 'bold';
  color?: 'primary' | 'secondary' | 'accent';
}) {
  return (
    <Text type="figure" hasTabularNumbers weight={weight} color={color}>
      {children}
    </Text>
  );
}
