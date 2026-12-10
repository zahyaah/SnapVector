// Converts simulated loops into SAM prompts with the web app's own loopToSamPrompt, so
// the benchmark feeds the models exactly what the app would for the same drawing.
import { readFileSync, writeFileSync } from 'node:fs';
import { runnerImport } from 'vite';

const { module } = await runnerImport(
  new URL('../src/lib/geometry/prompt.ts', import.meta.url).pathname,
);

for (const split of process.argv.slice(2)) {
  const file = (name) => new URL(`./data/${name}_${split}.json`, import.meta.url);
  const rows = JSON.parse(readFileSync(file('loops'), 'utf8'));
  const prompts = rows.map((row) => ({
    ann_id: row.ann_id,
    point: row.point,
    loops: row.loops.map((loop) => {
      const result = module.loopToSamPrompt(
        loop.map(([x, y]) => ({ x, y })),
        { width: row.width, height: row.height },
      );
      if (!result.ok) throw new Error(`degenerate loop for annotation ${row.ann_id}`);
      return { polygon: loop, points: result.value.points, box: result.value.box };
    }),
  }));
  writeFileSync(file('prompts'), `${JSON.stringify(prompts)}\n`);
  console.log(`${split}: ${prompts.length} prompt sets`);
}
