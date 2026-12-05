// Sends sample FASTA files through the frontend's own analyze() (src/api/analyze.ts)
// to the backend named by VITE_API_URL in .env.local, and prints what comes back,
// with our model's scores and its held-out evaluation (src/api/model.ts).
//
//     node scripts/check-backend.mjs <fasta> [<fasta> ...]
//
// Start the backend first: from backend/, .venv\Scripts\uvicorn app.main:app --port 8000

import { readFileSync } from 'node:fs';
import { basename } from 'node:path';
import { createServer } from 'vite';

const server = await createServer({
  server: { middlewareMode: true },
  appType: 'custom',
  logLevel: 'error',
});
const { analyze, AnalyzeError } = await server.ssrLoadModule('/src/api/analyze.ts');
const { fetchModelEvaluation, modelScoresById, isEvaluated } = await server.ssrLoadModule('/src/api/model.ts');

const evaluation = await fetchModelEvaluation();
if (evaluation) {
  console.log(`model-eval: ${evaluation.version}, trained ${evaluation.trained}, ${evaluation.split}`);
  for (const d of evaluation.drugs) {
    if (!isEvaluated(d)) { console.log(`  ${d.id.padEnd(4)} same as ${d.sameAs}`); continue; }
    console.log(`  ${d.id.padEnd(4)} spearman ${d.spearman.ours} vs ${d.spearman.hivdb}, exact ${d.levelAgreement.exact}, within one ${d.levelAgreement.withinOne}`);
  }
} else {
  console.log('model-eval: not available');
}

for (const file of process.argv.slice(2)) {
  console.log(`\n${basename(file)}`);
  try {
    const r = await analyze(readFileSync(file, 'utf8'));
    console.log(`  200  ${r.sample.id}, RT ${r.sample.codonRange.join('-')}, rules ${r.ruleSet.name} ${r.ruleSet.version} (${r.ruleSet.provenance})`);
    console.log(`  mutations: ${r.mutations.map((m) => m.id).join(', ') || 'none'}`);
    for (const d of r.drugs) {
      const why = d.contributions.map((c) => `${c.mutationId} ${c.penalty > 0 ? '+' : ''}${c.penalty}`).join(', ');
      console.log(`  ${d.id.padEnd(4)} ${String(d.score).padStart(4)}  ${d.level.padEnd(13)} ${why}`);
    }
    const model = modelScoresById(r);
    console.log(`  model: ${model ? [...model.values()].map((s) => `${s.id} ${s.predictedFold}x ${s.level}`).join(', ') : 'none'}`);
    console.log(`  warnings: ${r.warnings.join(' | ')}`);
    console.log(`  unsupported: ${r.unsupportedDrugs.map((d) => d.id).join(', ')}`);
  } catch (e) {
    if (!(e instanceof AnalyzeError)) throw e;
    console.log(`  error (${e.kind}): ${e.message}`);
  }
}
await server.close();
