import {Divider} from '@astryxdesign/core/Divider';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';

import type {AnalysisResponse} from '../domain/types';
import {Label} from '../themes/plate/Label';

function Item({label, value}: {label: string; value: string}) {
  return (
    <VStack gap={1}>
      <Label>{label}</Label>
      <Text>{value}</Text>
    </VStack>
  );
}

function SampleFacts({data}: {data: AnalysisResponse}) {
  const {sample, ruleSet} = data;
  const [from, to] = sample.codonRange;
  const bases = sample.ambiguousBases;
  return (
    <HStack gap={6} vAlign="end">
      <Item label="Sample" value={sample.id} />
      <Item label="Length" value={`${sample.lengthNt.toLocaleString('en-US')} nt`} />
      <Item label="Coverage" value={`${sample.region} codons ${from}–${to}`} />
      <Item label="Ambiguous" value={`${bases} ${bases === 1 ? 'base' : 'bases'}`} />
      <Item label="Rules" value={`${ruleSet.name.split(' ')[0]} ${ruleSet.version}`} />
    </HStack>
  );
}

/**
 * Title on the left, sample facts on the right, one hairline under both.
 * Every value comes from the response. The rule-set provenance and the
 * synthetic flag are not printed here; they are disclosed in the footer.
 * With no result (the last analysis failed), only the title is shown.
 */
export function HeaderBand({data}: {data: AnalysisResponse | null}) {
  return (
    <VStack gap={0}>
      <HStack vAlign="end" paddingBlockEnd={4}>
        <StackItem size="fill">
          <Heading level={2} accessibilityLevel={1}>HIV-1 Drug Resistance Explorer</Heading>
        </StackItem>
        {data && <SampleFacts data={data} />}
      </HStack>
      <Divider />
    </VStack>
  );
}
