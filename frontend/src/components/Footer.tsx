import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';

import type {AnalysisResponse} from '../domain/types';
import {Label} from '../themes/plate/Label';

/**
 * Scope sentence plus the two disclosures that used to sit in the header.
 * Both are driven by the data, so they vanish when real values land:
 * `ruleSet.provenance === 'placeholder'` and `sample.synthetic`.
 */
export function Footer({data}: {data: AnalysisResponse}) {
  const {ruleSet, sample} = data;
  const isPlaceholder = ruleSet.provenance === 'placeholder';
  return (
    <HStack gap={6} vAlign="start" paddingBlockStart={4}>
      <VStack maxWidth={380} gap={2}>
        <Text as="p" size="sm">
          <Text weight="bold" size="sm">Left deliberately out.</Text>
          {` The full Stanford HIVdb drug catalog, protease and integrase genes, and any clinical or treatment recommendation. Scores come from the ${ruleSet.name} ${ruleSet.version} penalty rules for the drugs listed.`}
          {isPlaceholder
            ? ` The penalty values are ${ruleSet.provenance}: they have not yet been transcribed from the published tables, so no score here is a published result.`
            : ''}
          {sample.synthetic
            ? ' The sequence is a synthetic demonstration sequence, not a sequenced patient sample.'
            : ''}
        </Text>
        {data.unsupportedDrugs.length > 0 && (
          <Text as="p" size="sm">
            {`Not scored, and never inferred: ${data.unsupportedDrugs.map(d => d.id).join(', ')}.`}
          </Text>
        )}
      </VStack>
      <StackItem size="fill" />
      <HStack className="plate-no-print">
        <Label>Hover a key row or a numbered node</Label>
      </HStack>
    </HStack>
  );
}
