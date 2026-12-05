// Sends sample FASTA files through the frontend's own analyze() (src/api/analyze.ts)
// to the backend named by VITE_API_URL in .env.local, and prints what comes back.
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
    console.log(`  warnings: ${r.warnings.join(' | ')}`);
    console.log(`  unsupported: ${r.unsupportedDrugs.map((d) => d.id).join(', ')}`);
  } catch (e) {
    if (!(e instanceof AnalyzeError)) throw e;
    console.log(`  error (${e.kind}): ${e.message}`);
  }
}
await server.close();
