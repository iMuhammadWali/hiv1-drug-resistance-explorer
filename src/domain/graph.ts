/**
 * The resistance network as data: ids, a fixed layered layout, and numbering.
 *
 * The figure and the results table are ONE structure. Both read `computeLayout()`, so a
 * node's number, position and id are identical in both, and `highlightedId`
 * (owned by the page) can refer to either.
 *
 * Nothing here is random or time-dependent. The same `AnalysisResponse` gives
 * the same layout on every load. A plate figure is drawn, not grown.
 */
import type {AnalysisResponse, DrugResult, Mutation, ResistanceLevel} from './types';

/* -------------------------------------------------------------------------- */
/*  Node ids                                                                  */
/* -------------------------------------------------------------------------- */

/** The single RT node. */
export const RT_ID = 'rt';

/** `mut:M184V` */
export const mutationNodeId = (mutationId: string) => `mut:${mutationId}`;

/** `drug:3TC` */
export const drugNodeId = (drugId: string) => `drug:${drugId}`;

/** `rt`, `mut:<mutation id>` or `drug:<drug id>`. Stable across loads. */
export type NodeId = string;

/* -------------------------------------------------------------------------- */
/*  Types                                                                     */
/* -------------------------------------------------------------------------- */

export type NodeKind = 'rt' | 'mutation' | 'drug';

/** 0 = RT, 1 = mutations, 2 = drugs (left to right). */
export type Column = 0 | 1 | 2;

interface NodeBase {
  id: NodeId;
  kind: NodeKind;
  column: Column;
  /** Name shown in the key: `HIV-1 RT`, `M184V`, `3TC`. */
  label: string;
  /** Centre, in layout units (see `GraphLayout.width` / `height`). */
  x: number;
  y: number;
  /** 1..n, the number printed in the node's circle and beside its key row. */
  number: number;
}

export interface RtNode extends NodeBase {
  kind: 'rt';
}

export interface MutationNode extends NodeBase {
  kind: 'mutation';
  mutation: Mutation;
}

export interface DrugNode extends NodeBase {
  kind: 'drug';
  drug: DrugResult;
  /** Shortcut for `drug.level`, to pick the wash. */
  level: ResistanceLevel;
}

export type GraphNode = RtNode | MutationNode | DrugNode;

/**
 * - `contains`: RT -> mutation (the mutation lives in RT).
 * - `contribution`: mutation -> drug, carries the penalty.
 *
 * There is no RT -> drug edge: every node has its own horizontal leader into
 * its results-table row, so nothing floats.
 */
export type EdgeKind = 'contains' | 'contribution';

export interface GraphEdge {
  id: string;
  kind: EdgeKind;
  /** Left-hand node id (always the column nearer RT). */
  source: NodeId;
  target: NodeId;
  /** Present on `contribution` edges only. */
  penalty?: number;
}

export interface GraphLayout {
  /** Layout space; use as an SVG viewBox `0 0 width height`. */
  width: number;
  height: number;
  /** Centre x of each column, indexed by `Column`. */
  columnX: readonly [number, number, number];
  /** Radius to draw a node circle at; layout guarantees no overlap at this size. */
  nodeRadius: number;
  /** In number order (RT, mutations, drugs): index i holds node number i + 1. */
  nodes: readonly GraphNode[];
  edges: readonly GraphEdge[];
  nodeById: ReadonlyMap<NodeId, GraphNode>;
  /** Where the figure meets the table: leaders run to here. */
  tableX: number;
  /** Top of node row 1 (the table header's height). */
  rowTop: number;
}

export interface LayoutOptions {
  width?: number;
  nodeRadius?: number;
  /**
   * Node ids top to bottom, as the results table currently shows its rows.
   * When the reader sorts the table, each node follows its row, so leaders
   * stay horizontal. Numbers are identities and never change. Omitted (or
   * incomplete) means the default order, which is the number order.
   */
  rowOrder?: readonly NodeId[] | null;
}

/* -------------------------------------------------------------------------- */
/*  Layout                                                                    */
/* -------------------------------------------------------------------------- */

/**
 * One pitch for the figure's node rows AND the results table's rows, in px.
 * Node n sits at `HEADER_HEIGHT + (n - 1) * ROW_PITCH + ROW_PITCH / 2`, which
 * is the vertical centre of table row n, so each leader is a straight
 * horizontal line.
 */
export const ROW_PITCH = 48;

/** Height of the table's header row; the figure leaves the same space on top. */
export const HEADER_HEIGHT = 40;

/** Node radius in px. */
export const NODE_RADIUS = 16;

/** Column centres as fractions of the figure width (740px at a 1280 viewport). */
const COLUMN_FRACTIONS = [0.081, 0.405, 0.703] as const;

const DEFAULTS = {
  width: 740,
  nodeRadius: NODE_RADIUS,
};

/**
 * Order mutations by the barycenter heuristic (the crossing-reduction step of
 * Sugiyama-style layered drawing): each mutation sorts by the mean index of
 * the drugs it contributes to, so edges toward upper drugs come from upper
 * mutations and contribution edges do not cross. Codon position (then id)
 * breaks ties. A mutation with no contributions has no barycenter, so it keeps
 * the slot it would have in plain codon order.
 */
function orderMutations(all: Mutation[], drugs: DrugResult[]): Mutation[] {
  const byCodon = [...all].sort(
    (a, b) => a.position - b.position || a.id.localeCompare(b.id),
  );
  const bary = new Map<string, number>();
  for (const m of byCodon) {
    const idx: number[] = [];
    drugs.forEach((d, i) => {
      if (d.contributions.some(c => c.mutationId === m.id)) {
        idx.push(i);
      }
    });
    if (idx.length > 0) {
      bary.set(m.id, idx.reduce((a, b) => a + b, 0) / idx.length);
    }
  }
  const ranked = byCodon
    .filter(m => bary.has(m.id))
    .sort((a, b) => bary.get(a.id)! - bary.get(b.id)!); // stable: codon breaks ties
  let next = 0;
  return byCodon.map(m => (bary.has(m.id) ? ranked[next++] : m));
}

/**
 * Fixed layered layout: RT -> mutations -> drugs, in layout units = px.
 *
 * Numbering is grouped: RT is 1, then the mutations in barycenter order, then
 * the drugs in `data.drugs` order. Node y is its row's centre
 * (`rowY(number)`), so the table row and the node share one line and every
 * leader is horizontal. Only x depends on `width`.
 */
export function computeLayout(
  data: AnalysisResponse,
  options: LayoutOptions = {},
): GraphLayout {
  const {width, nodeRadius} = {...DEFAULTS, ...options};
  const rowOrder = options.rowOrder ?? null;

  const drugs = data.drugs;
  const mutations = orderMutations(data.mutations, drugs);

  const columnX = COLUMN_FRACTIONS.map(f => f * width) as unknown as readonly [
    number,
    number,
    number,
  ];

  type Unnumbered =
    | Omit<RtNode, 'number' | 'y'>
    | Omit<MutationNode, 'number' | 'y'>
    | Omit<DrugNode, 'number' | 'y'>;

  const draft: Unnumbered[] = [];
  draft.push({
    id: RT_ID,
    kind: 'rt',
    column: 0,
    label: 'HIV-1 RT',
    x: columnX[0],
  });
  for (const mutation of mutations) {
    draft.push({
      id: mutationNodeId(mutation.id),
      kind: 'mutation',
      column: 1,
      label: mutation.id,
      x: columnX[1],
      mutation,
    });
  }
  for (const drug of drugs) {
    draft.push({
      id: drugNodeId(drug.id),
      kind: 'drug',
      column: 2,
      label: drug.name,
      x: columnX[2],
      drug,
      level: drug.level,
    });
  }

  // A stale or partial order (the data just changed) is ignored, not guessed.
  const rowIndex = new Map<NodeId, number>();
  if (rowOrder && rowOrder.length === draft.length) {
    rowOrder.forEach((id, i) => rowIndex.set(id, i));
  }
  const usable =
    rowIndex.size === draft.length && draft.every(n => rowIndex.has(n.id));

  const nodes = draft.map(
    (node, i) =>
      ({
        ...node,
        number: i + 1,
        y: rowY((usable ? rowIndex.get(node.id)! : i) + 1),
      }) as GraphNode,
  );
  const height = HEADER_HEIGHT + nodes.length * ROW_PITCH;
  const nodeById = new Map<NodeId, GraphNode>(nodes.map(node => [node.id, node]));

  const edges: GraphEdge[] = [];
  for (const mutation of mutations) {
    edges.push({
      id: `contains:${mutation.id}`,
      kind: 'contains',
      source: RT_ID,
      target: mutationNodeId(mutation.id),
    });
  }
  for (const drug of drugs) {
    for (const c of drug.contributions) {
      const source = mutationNodeId(c.mutationId);
      if (!nodeById.has(source)) {
        continue; // a contribution naming a mutation we did not detect
      }
      edges.push({
        id: `contribution:${c.mutationId}:${drug.id}`,
        kind: 'contribution',
        source,
        target: drugNodeId(drug.id),
        penalty: c.penalty,
      });
    }
  }

  return {
    width,
    height,
    columnX,
    nodeRadius,
    nodes,
    edges,
    nodeById,
    tableX: width,
    rowTop: HEADER_HEIGHT,
  };
}

/** Centre y of row `number` (1-based), shared by the node and the table row. */
export function rowY(number: number): number {
  return HEADER_HEIGHT + (number - 1) * ROW_PITCH + ROW_PITCH / 2;
}

/**
 * The node itself plus every node joined to it by an edge. Use it to dim
 * everything else when something is highlighted. `null` -> empty set.
 */
export function relatedNodeIds(
  layout: GraphLayout,
  id: NodeId | null,
): ReadonlySet<NodeId> {
  const related = new Set<NodeId>();
  if (id === null) {
    return related;
  }
  related.add(id);
  for (const edge of layout.edges) {
    if (edge.source === id) {
      related.add(edge.target);
    } else if (edge.target === id) {
      related.add(edge.source);
    }
  }
  return related;
}
