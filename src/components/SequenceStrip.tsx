import {Divider} from '@astryxdesign/core/Divider';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';

import type {AnalysisResponse} from '../domain/types';
import {Label} from '../themes/plate/Label';

import './sequence.css';

export interface SequenceStripProps {
  data: AnalysisResponse;
}

/*
 * A window, not the whole read. 240 codons wrapped over 12 lines buried the
 * two that matter, so the strip shows one line of WINDOW codons centred on
 * the detected mutations, with a ruler every 5 codons. The window is computed
 * from the data and its real range is printed in the header.
 */
const WINDOW = 38;
const W = 1184; // matches the 1184px content width; the svg scales with it
const CODON_W = 30; // px for the 3 bases of one codon, and its mark
const BASE_Y = 14;
const MARK_H = 20;
const TICK_Y = 30;
const NUM_Y = 46;
const H = 54;
/** Mutations closer than this share a window; the margin keeps them off the edge. */
const CLUSTER_SPAN = WINDOW - 6;
/** More windows than this stop being a strip. The table still lists every mutation. */
const MAX_WINDOWS = 6;

interface Win {
  start: number;
  end: number;
}

/**
 * One window per cluster of mutations. A real RT read can carry hits at
 * codons 41 and 215, 170 codons apart, and a single window centred between
 * them would show neither. Each window is fixed-size, centred on its cluster
 * and clamped to the read.
 */
function windowsFor(
  positions: number[],
  codonOffset: number,
  lastCodon: number,
): Win[] {
  const total = lastCodon - codonOffset + 1;
  const size = Math.min(WINDOW, total);
  const place = (mid: number): Win => {
    let start = Math.floor(mid - size / 2);
    start = Math.max(codonOffset, Math.min(start, lastCodon - size + 1));
    return {start, end: start + size - 1};
  };

  const sorted = [...new Set(positions)].sort((a, b) => a - b);
  if (sorted.length === 0) return [place(codonOffset + (size - 1) / 2)];

  const clusters: number[][] = [];
  for (const p of sorted) {
    const last = clusters[clusters.length - 1];
    if (last && p - last[0] <= CLUSTER_SPAN) last.push(p);
    else clusters.push([p]);
  }
  return clusters.map(c => place((c[0] + c[c.length - 1]) / 2));
}

const AMBIGUITY_NOTE = {
  reject: 'Mixed bases are rejected, not guessed.',
  flag: 'Mixed bases are flagged.',
  resolve: 'Mixed bases are resolved.',
} as const;

export function SequenceStrip({data}: SequenceStripProps) {
  const {nucleotides, codonOffset} = data.sequence;
  const {mutations, sample, warnings} = data;

  const total = Math.floor(nucleotides.length / 3);
  const lastCodon = codonOffset + total - 1;

  const all = windowsFor(
    mutations.map(m => m.position),
    codonOffset,
    lastCodon,
  );
  const windows = all.slice(0, MAX_WINDOWS);
  const hidden = all.length - windows.length;

  const notes = [
    `Aligned ${sample.alignmentMode}.`,
    AMBIGUITY_NOTE[sample.ambiguityPolicy],
    ...warnings,
    ...(hidden > 0
      ? [`${hidden} more window${hidden === 1 ? '' : 's'} of mutations not drawn; every mutation is listed in the table.`]
      : []),
  ].join(' ');

  return (
    <VStack gap={0}>
      {windows.map((w, i) => (
        <SequenceWindow
          key={w.start}
          data={data}
          start={w.start}
          end={w.end}
          total={total}
          isFirst={i === 0}
        />
      ))}
      <VStack paddingBlockEnd={3}>
        <Text size="sm" color="secondary">
          {notes}
        </Text>
      </VStack>
    </VStack>
  );
}

function SequenceWindow({
  data,
  start,
  end,
  total,
  isFirst,
}: {
  data: AnalysisResponse;
  start: number;
  end: number;
  total: number;
  isFirst: boolean;
}) {
  const {nucleotides, codonOffset} = data.sequence;
  const {mutations} = data;
  const size = end - start + 1;

  const hitByCodon = new Map(mutations.map(m => [m.position, m]));
  const step = size > 1 ? (W - CODON_W) / (size - 1) : 0;
  const cx = (i: number) => i * step + CODON_W / 2;

  const codons = Array.from({length: size}, (_, i) => {
    const num = start + i;
    const nt = (num - codonOffset) * 3;
    return {num, codon: nucleotides.slice(nt, nt + 3).toUpperCase()};
  });

  return (
    <VStack gap={0}>
      <HStack paddingBlock={3} vAlign="center">
        <StackItem size="fill">
          <Label>{`Sequence · codons ${start}–${end} of ${total}`}</Label>
        </StackItem>
        {isFirst && <Label>Mutation codons marked</Label>}
      </HStack>
      <Divider />
      <VStack paddingBlockStart={2} paddingBlockEnd={3}>
        <svg
          className="seq-svg"
          viewBox={`0 0 ${W} ${H}`}
          width="100%"
          role="img"
          aria-label={`RT codons ${start} to ${end} of ${total}. Mutation codons marked: ${mutations.map(m => `${m.id} at codon ${m.position}`).join(', ')}`}>
          {codons.map(({num, codon}, i) => {
            const hit = hitByCodon.get(num);
            const x = cx(i);
            return (
              <g key={num}>
                {hit && (
                  <rect
                    x={x - CODON_W / 2 - 1}
                    y={BASE_Y - 15}
                    width={CODON_W + 2}
                    height={MARK_H}
                    fill="var(--plate-wash-5)"
                  />
                )}
                <text
                  className={hit ? 'seq-base seq-base-hit' : 'seq-base'}
                  x={x}
                  y={BASE_Y}
                  textAnchor="middle">
                  {codon}
                </text>
                {num % 5 === 0 && (
                  <>
                    <line
                      className="seq-tickmark"
                      x1={x}
                      x2={x}
                      y1={TICK_Y - 5}
                      y2={TICK_Y}
                    />
                    <text className="seq-num" x={x} y={NUM_Y} textAnchor="middle">
                      {num}
                    </text>
                  </>
                )}
                {hit && (
                  <text className="seq-tag" x={x} y={NUM_Y} textAnchor="middle">
                    {hit.id}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </VStack>
    </VStack>
  );
}
