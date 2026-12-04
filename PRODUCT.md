# HIV-1 Drug Resistance Explorer — PRODUCT.md

Educational tool. Takes an HIV-1 RT nucleotide sequence (FASTA), reports which
antiretrovirals the virus is likely resistant to, and why. **Not for clinical use.**

- **Course:** Bioinformatics, FAST-NUCES Lahore. Prof. Rushda Muneer.
- **Team:** Muhammad Wali (23L-0855), Alizeh Adeel (23L-0674), Rayan Irfan (23L-0587).
- **Primary user:** the author, demoing live on a projector to faculty and
  bioinformatics evaluators. Optimise for that, not for solo browsing.
- **Demo machine:** ThinkPad T14 Gen 1, Intel integrated graphics. Assume no
  reliable WebGL and no headroom for heavy animation.

## Scope

| Committed | Sequence processing; a versioned subset of HIVdb rules; downloadable report; interactive resistance network; verification against HIVdb/Sierra. |
|---|---|
| Left deliberately out | Full Stanford drug catalog; protease and integrase pipelines; clinical/treatment recommendations; any heuristic or AI inference for unsupported drugs. |

Unsupported drugs are **labelled as unsupported in the UI**, never inferred.

### Drugs

Five, two classes: 3TC, FTC, TDF (NRTI); EFV, NVP (NNRTI).

Not a hardcoded limit — the drug list and every penalty live in
`src/domain/rules.json`, and the scorer iterates over whatever that file holds.
Adding a drug is a data edit, not a code change.

### Score → level thresholds (HIVdb)

`<10` Susceptible · `10–14` Potential low-level · `15–29` Low-level ·
`30–59` Intermediate · `≥60` High-level

### Still undecided

- Which exact HIVdb algorithm version to pin.
- Mixed bases (IUPAC `R`/`Y`/`N`): reject, flag, or resolve. Leaning
  reject-with-a-clear-message.
- Whether 3D survives into the final build or 2D becomes the only view.

### ⚠ Penalty values are placeholders

The numbers in `rules.json` are plausible but **not yet transcribed from the
Stanford HIVdb tables**. `rules.json` carries `"provenance": "placeholder"` and
the UI prints that word in the provenance line. Replacing them with real values
and flipping that field to `"hivdb-<version>"` is a blocking task before submission.

## Stack

- **Frontend:** React 19 + Vite + TypeScript.
- **Design system:** Astryx (`@astryxdesign/core`, StyleX). Astryx owns the
  chrome — theme, type, tables, controls, spacing. Authored SVG owns the
  resistance figure, because no design system ships one.
- **Craft rules:** impeccable. Surface mode is **Operate**. `npx impeccable
  detect` stays at zero findings.
- **Backend (later):** Python, FastAPI, Biopython. The frontend reads
  `src/data/demo-response.ts`, typed to the exact shape FastAPI will return, so
  the swap is one fetch call.
- **Report:** HTML/CSS template printed to PDF from the browser. WeasyPrint is
  painful to install on Windows; browser print is the same output with no
  install risk.

## Design direction — Direction 1, the anatomical plate

The world lends **four things only: type, palette, density, and one signature
move.** It never supplies the layout, the navigation model, or the controls.
All controls are standard web components.

- **Type:** Georgia (serif) for body and figure captions. Labels and column
  heads in small letterspaced uppercase, 11–12px, `letter-spacing: .12em`, sans.
- **Palette (binding):** red, pink, white, ink. **No blue, purple, cyan, teal
  or green anywhere**, including Astryx status colours — all four status seeds
  are repointed into the red family. White ground `#FFFFFF`, ink `#1A1A1A`,
  deep red `#A4161A`, pink `#E85D75`, light pink `#F7C5CD`, hairline `#D8D2D2`.
- Resistance level reads as **wash intensity** — deeper red = more resistant,
  the way an atlas plate uses deeper wash.
- **Density:** dense and orderly. Figure dominant left, compact numbered key right.
- **Light mode only.** `colorModes = ['light']`. A white-ground plate has no
  dark counterpart that isn't a different design.

### Signature move — numbered leader lines

The resistance network is the plate's figure. Each node carries **only a number**
in a small circle — no text labels on the figure. Thin leader lines run out to
the numbered table beside it, where the names live.

This is the whole point of the direction: it is *why* labels never collide,
which was a real bug in an earlier build.

### Four raises (all must stay visible)

1. Hairlines and leader lines divide the page, **not card boxes**. No rounded
   cards. Rules and whitespace only.
2. Full-strength colour at **panel scale** — resistance level is a filled field
   of real size, never a small pill badge.
3. The **raw sequence stays visible** as a dense horizontal nucleotide strip
   with the mutation codons marked on it.
4. **Figure and table are one structure** — hovering a row highlights its node
   and vice versa.

### One table, not two

The numbered key and the drug results table are **the same table**: `NO. ·
NAME · SCORE · LEVEL`, sortable, sitting directly right of the figure. An
earlier build had a key beside the figure and a separate results table below,
which said everything twice. RT and the mutations occupy rows too, with an em
dash for score, so all eight nodes are keyed in one place.

### Page composition

Header (title left, sample metadata right) → toolbar (FASTA chooser, paste
field, Analyze, Download PDF report) → `FIG. 1` caption line → figure and table
side by side, split by a vertical hairline → windowed sequence strip → footer.

The sequence strip shows a **window around the detected mutations** (codons
163–200 of 240), not all 240 codons. One line, with a ruler and the mutation
codons marked.

### Dropped from the earlier build

- The **reference-range bar** per drug row. It was a true scale and it worked,
  but the approved composition has no column for it and the LEVEL cell already
  carries severity as wash. Kept in git history; revisit only if the examiners
  want the score's position on the scale shown.
- The separate **unsupported drugs table**. The footer's "left deliberately
  out" sentence now carries that commitment in prose.
- The **2D/3D toggle** on the figure. `probeWebGL()` and the renderer seam stay
  in the source, unused, so the WebGL guard survives if 3D returns.

## Graph layout: row-aligned, deterministic

`design/reference.png` is the approved composition and overrides anything here
that contradicts it.

**RT → mutations → drugs**, left to right. Positions are computed from the data,
identical on every load.

The key constraint: **node centres sit at the results table's row centres**, on
one shared 48px pitch. Node 1 is level with row 1, node 8 with row 8. That makes
every leader line a straight horizontal run with **zero crossings**, and it is
why the figure and the table read as one structure.

Node numbering is grouped — RT, then mutations, then drugs — matching the table.
Within the mutation column, order is the **barycenter** of the drug rows each
mutation points at (the Sugiyama crossing-reduction heuristic), with codon
position as the tiebreaker. For this demo that puts M184V above Y181C, so no
contribution edge crosses another.

Contribution edges take the colour of the drug they point at, and their weight
follows the penalty.

Rejected: settle-then-freeze. Leader lines only work if node positions are
stable; a force sim reshuffles them on every cold load. A plate figure is drawn,
not grown.

**No structural RT→drug edges.** An earlier build added them so that a drug with
no contributing mutation (TDF) would not float. The approved design solves it
differently: every drug is anchored by its own horizontal leader into its table
row, so nothing floats without the extra lines. The trade is that the figure no
longer states visually that all five drugs act on RT; the caption carries it.

## Hard-won constraints — do not repeat these mistakes

1. **WebGL will fail somewhere.** A previous build threw an uncaught
   `THREE.WebGLRenderer: Error creating WebGL context` and left the graph area
   blank with no message. Guarding against the *library failing to load* is not
   enough — guard the *renderer failing to initialise* too. Fall back to 2D
   automatically, say so visibly, and disable the 3D toggle.
2. **Default to 2D.** More readable at this size, and it always works. 3D is opt-in.
3. **CDN dependencies are a demo-day risk.** Pin versions, bundle rather than
   CDN-load. (`three-spritetext` needs a global `THREE` whose version must match
   the one inside `3d-force-graph`; a mismatched `three` broke rendering.)
4. **Nothing floats.** See the structural-link rule above.

## Rejected

- **Direction 3, the ranked board.** Its signature move is live re-ranking.
  Nothing here re-ranks — analysis runs once and scores are final.
- **Direction 2 as the whole design.** Drops the network for a matrix, costing
  a deliverable the proposal commits to. Only its reference-range bar is kept.

## Working preferences

- Short, punchy answers with headings. Diagrams where they help.
- Say plainly when something is a bad idea, and why.
- Delegate coding and routine work to Sonnet subagents.

## Backend wiring: the only thing left

The UI is finished and tested. Wiring the backend is one environment variable
plus one endpoint.

1. Copy `.env.example` to `.env.local` (sets `VITE_API_URL`).
2. Implement `POST /analyze` in FastAPI:
   - request `{ "fasta": "<raw FASTA text>" }`
   - `200` an `AnalysisResponse` exactly as typed in `src/domain/types.ts`
   - `4xx` `{ "detail": "<message a person can read>" }`, shown to the user as is
3. Allow the Vite dev origin in CORS (`http://localhost:5173`).

`src/api/analyze.ts` is the only file that talks to the network. It already
sends the request, maps errors to readable messages, and shape-checks the reply
so a wrong payload cannot crash the page.

Until `VITE_API_URL` is set: an empty box runs the bundled demo sample, and a
pasted sequence is validated and then refused with "no backend connected". The
UI never fakes a result for input it cannot analyse.

Client-side validation mirrors the backend policy (one record, nucleotides only,
mixed bases rejected, at least 300 nt). Keep the server's checks in step.

### What is tested

Browser-tested: hover and keyboard highlight both ways, sort with nodes
following rows, loading and every error state, file upload, multi-line paste,
no overflow and exact node/row alignment from 800 to 1920 px, and a one-page
A4 PDF with wash fills intact.
