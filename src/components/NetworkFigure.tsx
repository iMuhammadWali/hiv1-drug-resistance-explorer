import {useLayoutEffect, useMemo, useRef, useState} from 'react';

import {VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';

import {
  computeLayout,
  relatedNodeIds,
  type GraphEdge,
  type GraphLayout,
  type GraphNode,
} from '../domain/graph';
import type {AnalysisResponse} from '../domain/types';
import {Label} from '../themes/plate/Label';
import {WASH_RAMP, wash} from '../themes/plate/wash';
import './network.css';

export interface NetworkFigureProps {
  data: AnalysisResponse;
  /** Node id (see `domain/graph.ts`) currently highlighted, from figure or table. */
  highlightedId: string | null;
  /** Node ids in the order the results table shows its rows (null = default). */
  rowOrder?: readonly string[] | null;
  onHighlight: (id: string | null) => void;
}

/* -------------------------------------------------------------------------- */
/*  WebGL guard                                                               */
/* -------------------------------------------------------------------------- */

/**
 * Can this browser actually create a WebGL context? Tries `webgl2`, then
 * `webgl`, on a throwaway canvas. A thrown error and a null context both mean
 * unavailable. Checking that a library downloaded is not enough: the earlier
 * build failed at context creation and left the graph area blank.
 */
export function probeWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    const context =
      canvas.getContext('webgl2') ??
      canvas.getContext('webgl') ??
      null;
    return context !== null;
  } catch {
    return false;
  }
}

/*
 * The seam for the 3D renderer, parked. Nothing mounts it: the reference has
 * no 2D/3D control. Restore it, with `probeWebGL()` above as the guard, if 3D
 * ships.
 *
 * function Renderer3DSlot(_props: {layout: GraphLayout; onFailure: () => void}) {
 *   // Create the WebGL context inside try/catch; call onFailure on any error
 *   // so the figure drops back to 2D with a visible message.
 *   return null;
 * }
 */

/* -------------------------------------------------------------------------- */
/*  Drawing helpers                                                           */
/* -------------------------------------------------------------------------- */

/** Heavier penalty, heavier line. 30 -> about 3, 60 -> about 5. */
const penaltyWidth = (penalty: number) =>
  Math.min(7, 1 + Math.max(0, penalty) * 0.07);

/** Horizontal leader: node's right edge to the table edge, at the node's own y. */
function leaderPath(layout: GraphLayout, node: GraphNode): string {
  return `M${node.x + layout.nodeRadius},${node.y} H${layout.tableX}`;
}

/** Fill of the drug a contribution edge points at. */
function edgeStroke(layout: GraphLayout, edge: GraphEdge): string | undefined {
  const target = layout.nodeById.get(edge.target);
  return target?.kind === 'drug' ? wash(target.level).fill : undefined;
}

function nodeLabel(node: GraphNode): string {
  switch (node.kind) {
    case 'rt':
      return `${node.number}, HIV-1 reverse transcriptase`;
    case 'mutation':
      return `${node.number}, mutation ${node.label}`;
    case 'drug':
      return `${node.number}, ${node.label}, ${wash(node.level).label} resistance`;
  }
}

/* -------------------------------------------------------------------------- */
/*  Component                                                                 */
/* -------------------------------------------------------------------------- */

/** Width the figure is drawn at when it has not been measured yet. */
const DEFAULT_WIDTH = 740;

/**
 * The plate's figure: one authored SVG, no text labels. Nodes carry only a
 * number; names live in the table. The SVG is drawn 1 unit = 1 px, at its
 * measured width, so node rows keep the table's pitch at any width.
 */
export function NetworkFigure({
  data,
  highlightedId,
  onHighlight,
  rowOrder = null,
}: NetworkFigureProps) {
  const [width, setWidth] = useState(DEFAULT_WIDTH);
  const layout = useMemo(
    () => computeLayout(data, {width, rowOrder}),
    [data, width, rowOrder],
  );
  const related = useMemo(
    () => relatedNodeIds(layout, highlightedId),
    [layout, highlightedId],
  );

  const svgRef = useRef<SVGSVGElement>(null);
  useLayoutEffect(() => {
    const svg = svgRef.current;
    if (!svg) {
      return;
    }
    const measure = () => {
      const w = Math.round(svg.getBoundingClientRect().width);
      if (w > 0) {
        setWidth(w);
      }
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(svg);
    return () => observer.disconnect();
  }, []);

  const active = highlightedId !== null;
  const nodeDim = (id: string) => active && !related.has(id);
  const edgeDim = (edge: GraphEdge) =>
    active && edge.source !== highlightedId && edge.target !== highlightedId;

  const edgesByKind = (kind: GraphEdge['kind']) =>
    layout.edges.filter(edge => edge.kind === kind);

  return (
    <div className="plate-figure">
      <svg
        ref={svgRef}
        className="plate-net"
        width="100%"
        height={layout.height}
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        role="group"
        aria-label="Resistance network: reverse transcriptase, detected mutations and drugs">
        <g>
          {edgesByKind('contains').map(edge => {
            const a = layout.nodeById.get(edge.source)!;
            const b = layout.nodeById.get(edge.target)!;
            return (
              <path
                key={edge.id}
                className="edge edge-contains fade"
                data-dim={edgeDim(edge)}
                d={`M${a.x},${a.y} L${b.x},${b.y}`}
              />
            );
          })}
        </g>
        <g>
          {edgesByKind('contribution').map(edge => {
            const a = layout.nodeById.get(edge.source)!;
            const b = layout.nodeById.get(edge.target)!;
            return (
              <path
                key={edge.id}
                className="edge fade"
                data-dim={edgeDim(edge)}
                stroke={edgeStroke(layout, edge)}
                strokeWidth={penaltyWidth(edge.penalty ?? 0)}
                d={`M${a.x},${a.y} L${b.x},${b.y}`}
              />
            );
          })}
        </g>

        {/* Leader lines: one per node, horizontal into its table row. */}
        <g>
          {layout.nodes.map(node => (
            <path
              key={node.id}
              className="leader fade"
              data-dim={nodeDim(node.id)}
              d={leaderPath(layout, node)}
            />
          ))}
        </g>

        {/* Nodes, in number order so Tab follows the table. */}
        <g>
          {layout.nodes.map(node => {
            const w = node.kind === 'drug' ? wash(node.level) : null;
            return (
              <g
                key={node.id}
                className={`node node-${node.kind} fade`}
                data-dim={nodeDim(node.id)}
                data-active={highlightedId === node.id}
                transform={`translate(${node.x} ${node.y})`}
                tabIndex={0}
                role="img"
                aria-label={nodeLabel(node)}
                onMouseEnter={() => onHighlight(node.id)}
                onMouseLeave={() => onHighlight(null)}
                onFocus={() => onHighlight(node.id)}
                onBlur={() => onHighlight(null)}>
                <circle className="node-hit" r={layout.nodeRadius + 6} />
                <circle className="node-ring" r={layout.nodeRadius + 4} />
                <circle
                  className="node-disc"
                  r={layout.nodeRadius}
                  fill={w?.fill}
                />
                <text className="node-number" fill={w?.onFill}>
                  {node.number}
                </text>
              </g>
            );
          })}
        </g>
      </svg>

      <VStack className="plate-legend" gap={2}>
        <Label>Wash = resistance level</Label>
        <ul className="plate-legend-list">
          {WASH_RAMP.map(w => (
            <li key={w.level} className="plate-legend-item">
              <span
                className="plate-legend-swatch"
                data-step={w.step}
                aria-hidden="true"
              />
              <Text>{w.label}</Text>
            </li>
          ))}
        </ul>
      </VStack>
    </div>
  );
}
