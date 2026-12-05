import type {CSSProperties} from 'react';

import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';

import {isEvaluated} from '../api/model';
import type {ModelDrugEvaluation, ModelEvaluation as Evaluation} from '../domain/types';
import {Figure, Label} from '../themes/plate/Label';
import {LEVEL_LABEL} from '../themes/plate/wash';

import './model.css';

const SHORT: Record<string, string> = {
  susceptible: 'S',
  'potential-low': 'PL',
  low: 'L',
  intermediate: 'I',
  high: 'H',
};

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

function Stat({label, value}: {label: string; value: string}) {
  return (
    <HStack gap={2} vAlign="center">
      <span className="plate-stat-label">
        <Label>{label}</Label>
      </span>
      <Figure>{value}</Figure>
    </HStack>
  );
}

/**
 * Confusion matrix as a shaded grid: HIVdb level down, our level across.
 * Each cell's shade is its share of the row, so every HIVdb level reads on
 * its own scale. The diagonal (agreement) is outlined.
 */
function ConfusionGrid({drug}: {drug: ModelDrugEvaluation}) {
  const {levels, counts} = drug.confusion;
  return (
    <table className="plate-confusion">
      <caption className="plate-sr-only">
        {`${drug.id}: rows are the HIVdb level, columns our model's level, ${drug.test} held-out isolates.`}
      </caption>
      <thead>
        <tr>
          <th scope="col" className="plate-confusion-corner">
            <span aria-hidden="true">HIVdb ↓ ours →</span>
          </th>
          {levels.map(level => (
            <th key={level} scope="col" title={LEVEL_LABEL[level]}>
              {SHORT[level]}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {counts.map((row, i) => {
          const total = row.reduce((a, b) => a + b, 0);
          return (
            <tr key={levels[i]}>
              <th scope="row" title={LEVEL_LABEL[levels[i]]}>
                {SHORT[levels[i]]}
              </th>
              {row.map((n, j) => {
                const share = total > 0 ? n / total : 0;
                return (
                  <td
                    key={levels[j]}
                    data-diagonal={i === j}
                    data-dark={share > 0.55}
                    style={{'--share': `${Math.round(share * 100)}%`} as CSSProperties}
                    title={`HIVdb ${LEVEL_LABEL[levels[i]]}, ours ${LEVEL_LABEL[levels[j]]}: ${n}`}>
                    {n}
                  </td>
                );
              })}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function DrugPanel({drug, aliases}: {drug: ModelDrugEvaluation; aliases: string[]}) {
  return (
    <VStack gap={2} className="plate-eval-drug">
      <HStack gap={2} vAlign="end">
        <Text weight="bold">{drug.id}</Text>
        <Text size="sm" color="secondary">
          {`${drug.test} held out${aliases.length > 0 ? `; ${aliases.join(', ')} uses this model` : ''}`}
        </Text>
      </HStack>
      <Stat label="Spearman ours" value={drug.spearman.ours.toFixed(3)} />
      <Stat label="Spearman HIVdb" value={drug.spearman.hivdb.toFixed(3)} />
      <Stat label="Exact level" value={pct(drug.levelAgreement.exact)} />
      <Stat label="Within one" value={pct(drug.levelAgreement.withinOne)} />
      <ConfusionGrid drug={drug} />
    </VStack>
  );
}

/**
 * How our model did on isolates held out of training (GET /model-eval).
 * Screen only: the printed report carries the per-sample table and the note.
 */
export function ModelEvaluation({evaluation}: {evaluation: Evaluation}) {
  const aliases = (id: string) =>
    evaluation.drugs.filter(d => !isEvaluated(d) && d.sameAs === id).map(d => d.id);
  return (
    <VStack gap={3} paddingBlock={4} className="plate-model plate-no-print">
      <HStack gap={3} vAlign="center">
        <Text weight="bold" type="label">
          TABLE 2
        </Text>
        <Text>
          <em>
            Our model on held-out isolates, against the measured fold change and
            against HIVdb.
          </em>
        </Text>
      </HStack>
      <Text>Comparable to HIVdb on held-out data; random split, one seed.</Text>
      <HStack gap={6} vAlign="start" wrap="wrap">
        {evaluation.drugs.filter(isEvaluated).map(drug => (
          <DrugPanel key={drug.id} drug={drug} aliases={aliases(drug.id)} />
        ))}
      </HStack>
      <Text as="p" size="sm" color="secondary">
        {`Grids: rows are HIVdb's level, columns ours (S susceptible, PL potential low-level, L low-level, I intermediate, H high-level); shade is the share of the row, the outlined diagonal is agreement. Spearman is the rank correlation with the lab's measured fold change. Model ${evaluation.version}, trained ${evaluation.trained}, ${evaluation.split}.`}
      </Text>
    </VStack>
  );
}
