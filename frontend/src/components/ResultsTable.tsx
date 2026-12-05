import {useEffect, useMemo, type MouseEvent} from 'react';

import {VStack} from '@astryxdesign/core/Layout';
import {
  Table,
  pixel,
  proportional,
  useTableSortable,
  useTableSortableState,
  type TableColumn,
} from '@astryxdesign/core/Table';
import {Text} from '@astryxdesign/core/Text';

import {computeLayout, relatedNodeIds, type GraphNode} from '../domain/graph';
import type {AnalysisResponse} from '../domain/types';
import {Figure, Label} from '../themes/plate/Label';
import {RESISTANCE_LEVELS, wash} from '../themes/plate/wash';

import './network.css';

export interface ResultsTableProps {
  data: AnalysisResponse;
  /** Node id (see `domain/graph.ts`) currently highlighted, from figure or table. */
  highlightedId: string | null;
  onHighlight: (id: string | null) => void;
  /** Called with the row ids top to bottom whenever the sort changes them. */
  onOrderChange?: (ids: string[]) => void;
}

interface Row extends Record<string, unknown> {
  id: string;
  number: number;
  name: string;
  nameNote: string;
  /** null renders an em dash and sorts below every number. */
  score: number | null;
  level: string;
  levelNote: string;
  /** 1..5 for a drug row; null leaves the LEVEL cell unwashed. */
  washStep: number | null;
  /** Position on the resistance ramp; -1 for rows that are not drugs. */
  levelRank: number;
}

/** `+60`, `-10`: a penalty with its sign. HIVdb penalties can be negative. */
const signed = (penalty: number) => `${penalty > 0 ? '+' : ''}${penalty}`;

/** `→ 3TC +60, FTC +60`: the drugs a mutation adds penalty to. */
function contributionNote(data: AnalysisResponse, mutationId: string): string {
  // Heaviest penalty first; ties keep `data.drugs` order (sort is stable).
  const parts = data.drugs
    .flatMap(drug =>
      drug.contributions
        .filter(c => c.mutationId === mutationId)
        .map(c => ({drug: drug.id, penalty: c.penalty})),
    )
    .sort((a, b) => b.penalty - a.penalty)
    .map(c => `${c.drug} ${signed(c.penalty)}`);
  return parts.length > 0 ? `→ ${parts.join(', ')}` : 'no drug affected';
}

function buildRow(data: AnalysisResponse, node: GraphNode): Row {
  const [lo, hi] = data.sample.codonRange;
  switch (node.kind) {
    case 'rt':
      return {
        id: node.id,
        number: node.number,
        name: node.label,
        nameNote: 'Protein',
        score: null,
        level: 'Reverse transcriptase',
        levelNote: `Codons ${lo}–${hi} analysed`,
        washStep: null,
        levelRank: -1,
      };
    case 'mutation':
      return {
        id: node.id,
        number: node.number,
        name: node.label,
        nameNote: 'Mutation',
        score: null,
        level: 'Detected',
        levelNote: contributionNote(data, node.mutation.id),
        washStep: null,
        levelRank: -1,
      };
    case 'drug': {
      const w = wash(node.level);
      const from = node.drug.contributions.map(
        c => `from ${c.mutationId} ${signed(c.penalty)}`,
      );
      return {
        id: node.id,
        number: node.number,
        name: node.drug.id,
        nameNote: node.drug.drugClass,
        score: node.drug.score,
        level:
          node.level === 'susceptible' ? w.label : `${w.label} resistance`,
        levelNote: from.length > 0 ? from.join(', ') : 'no contributing mutation',
        washStep: w.step,
        levelRank: RESISTANCE_LEVELS.indexOf(node.level),
      };
    }
  }
}

const compareRank = (a: Row, b: Row) => a.levelRank - b.levelRank;
const compareScore = (a: Row, b: Row) => (a.score ?? -1) - (b.score ?? -1);
const compareName = (a: Row, b: Row) => a.name.localeCompare(b.name);

/**
 * The key and the drug results in one table, to the right of the figure. Row n
 * is node n: both share `ROW_PITCH`, so each row is level with the leader that
 * points at it (until the reader sorts the table, which is what sorting is
 * for). Hover or focus a row to light its node and neighbours.
 */
export function ResultsTable({
  data,
  highlightedId,
  onHighlight,
  onOrderChange,
}: ResultsTableProps) {
  const layout = useMemo(() => computeLayout(data), [data]);
  const related = useMemo(
    () => relatedNodeIds(layout, highlightedId),
    [layout, highlightedId],
  );
  const rows = useMemo(
    () => layout.nodes.map(node => buildRow(data, node)),
    [data, layout],
  );

  const {sortedData, sortConfig} = useTableSortableState<Row>({
    data: rows,
    comparators: {name: compareName, score: compareScore, level: compareRank},
  });
  const sortPlugin = useTableSortable<Row>(sortConfig);

  // Tell the figure where each row now sits so its nodes follow.
  useEffect(() => {
    onOrderChange?.(sortedData.map(r => r.id));
  }, [sortedData, onOrderChange]);

  const cellProps = (row: Row) => ({
    'data-dim': highlightedId !== null && !related.has(row.id),
    'data-active': highlightedId === row.id,
  });

  const columns: TableColumn<Row>[] = [
    {
      key: 'number',
      header: <Label>No.</Label>,
      width: pixel(53),
      renderCell: row => (
        <div
          {...cellProps(row)}
          tabIndex={0}
          aria-label={`${row.number}, ${row.name}`}
          onFocus={() => onHighlight(row.id)}
          onBlur={() => onHighlight(null)}>
          <Figure weight="semibold">{String(row.number)}</Figure>
        </div>
      ),
    },
    {
      key: 'name',
      header: <Label>Name</Label>,
      sortable: true,
      width: pixel(96),
      renderCell: row => (
        <VStack gap={0} {...cellProps(row)}>
          <Text>{row.name}</Text>
          <Text type="supporting" color="secondary" className="plate-sans-note">
            {row.nameNote}
          </Text>
        </VStack>
      ),
    },
    {
      key: 'score',
      header: <Label>Score</Label>,
      sortable: true,
      align: 'end',
      width: pixel(92),
      renderCell: row => (
        <div {...cellProps(row)} data-num="true">
          {row.score === null ? (
            <Text>—</Text>
          ) : (
            <Figure weight="semibold">{String(row.score)}</Figure>
          )}
        </div>
      ),
    },
    {
      key: 'level',
      header: <Label>Level</Label>,
      sortable: true,
      width: proportional(1),
      renderCell: row => (
        <VStack
          gap={0}
          {...cellProps(row)}
          data-wash={row.washStep === null ? undefined : row.washStep}>
          <Text color="inherit">{row.level}</Text>
          <Text type="supporting" color="inherit">
            {row.levelNote}
          </Text>
        </VStack>
      ),
    },
  ];

  // Hover over any cell lights its row's node. Delegated: the rows come from
  // the table, and sorting moves them.
  const rowAt = (event: MouseEvent<HTMLDivElement>): Row | undefined => {
    const tr = (event.target as HTMLElement).closest('tbody tr');
    if (!tr || !tr.parentElement) {
      return undefined;
    }
    return sortedData[Array.from(tr.parentElement.children).indexOf(tr)];
  };

  return (
    <div
      className="plate-results-wrap"
      onMouseOver={event => {
        const row = rowAt(event);
        if (row) {
          onHighlight(row.id);
        }
      }}
      onMouseLeave={() => onHighlight(null)}>
      <Table<Row>
        className="plate-results"
        density="compact"
        dividers="rows"
        idKey="id"
        data={sortedData}
        columns={columns}
        plugins={{sort: sortPlugin}}
      />
    </div>
  );
}
