import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Table, pixel, proportional, type TableColumn} from '@astryxdesign/core/Table';
import {Text} from '@astryxdesign/core/Text';

import type {AnalysisResponse, ModelScore, ResistanceLevel} from '../domain/types';
import {Figure, Label} from '../themes/plate/Label';
import {wash} from '../themes/plate/wash';

import './model.css';

interface Row extends Record<string, unknown> {
  id: string;
  drugClass: string;
  score: number;
  level: ResistanceLevel;
  model: ModelScore | undefined;
}

/** `58×`, `7.7×`, `0.37×`: two significant figures are all the model earns. */
function formatFold(fold: number): string {
  return `${fold >= 10 ? fold.toFixed(0) : fold >= 1 ? fold.toFixed(1) : fold.toFixed(2)}×`;
}

/** A resistance level as a small washed badge. */
export function LevelBadge({level}: {level: ResistanceLevel}) {
  const w = wash(level);
  return (
    <span className="plate-badge" data-step={w.step}>
      {w.label}
    </span>
  );
}

/**
 * HIVdb's result per drug, unchanged, with our experimental model beside it.
 * HIVdb comes first and is the reference; the model is a second opinion.
 * Render only when the response has model scores (see api/model.ts).
 */
export function ModelComparison({
  data,
  scores,
}: {
  data: AnalysisResponse;
  scores: Map<string, ModelScore>;
}) {
  const rows: Row[] = data.drugs.map(d => ({
    id: d.id,
    drugClass: d.drugClass,
    score: d.score,
    level: d.level,
    model: scores.get(d.id),
  }));

  const columns: TableColumn<Row>[] = [
    {
      key: 'id',
      header: <Label>Drug</Label>,
      width: pixel(96),
      renderCell: row => (
        <VStack gap={0}>
          <Text>{row.id}</Text>
          <Text type="supporting" color="secondary" className="plate-sans-note">
            {row.drugClass}
          </Text>
        </VStack>
      ),
    },
    {
      key: 'score',
      header: <Label>HIVdb score</Label>,
      align: 'end',
      width: pixel(110),
      renderCell: row => <Figure weight="semibold">{String(row.score)}</Figure>,
    },
    {
      key: 'level',
      header: <Label>HIVdb level</Label>,
      width: proportional(1),
      renderCell: row => <LevelBadge level={row.level} />,
    },
    {
      key: 'model',
      header: <Label>Our model (experimental)</Label>,
      width: proportional(1),
      renderCell: row =>
        row.model ? (
          <HStack gap={3} vAlign="center">
            <span className="plate-fold">
              <Figure>{formatFold(row.model.predictedFold)}</Figure>
            </span>
            <LevelBadge level={row.model.level} />
          </HStack>
        ) : (
          <Text color="secondary">—</Text>
        ),
    },
    {
      key: 'match',
      header: <Label>Same level</Label>,
      align: 'center',
      width: pixel(104),
      renderCell: row =>
        row.model?.level === row.level ? (
          <span className="plate-match" title="Our level matches HIVdb's" aria-label="Matches HIVdb">
            ✓
          </span>
        ) : (
          <span className="plate-sr-only">Differs from HIVdb</span>
        ),
    },
  ];

  return (
    <VStack gap={3} paddingBlock={4} className="plate-model">
      <HStack gap={3} vAlign="center">
        <Text weight="bold" type="label">
          TABLE 1
        </Text>
        <Text>
          <em>HIVdb result for {data.sample.id}, with our experimental model beside it.</em>
        </Text>
      </HStack>
      <Table<Row>
        className="plate-model-table"
        density="compact"
        dividers="rows"
        idKey="id"
        data={rows}
        columns={columns}
      />
      <Text as="p" size="sm" color="secondary">
        Our model is experimental: a linear model of fold change trained on
        Stanford&apos;s genotype–phenotype data, cut into the same five levels.
        HIVdb {data.ruleSet.version} is the reference result; do not use the
        model on its own.
      </Text>
    </VStack>
  );
}
