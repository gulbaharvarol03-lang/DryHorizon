// Çalıştır: node tests/web_sim.test.mjs
import assert from "node:assert/strict";
import "../docs/data.js";
import "../docs/sim.js";

const run = globalThis.createSim(globalThis.DATA);
for (const [name, sc] of Object.entries(DATA.scenarios)) {
  const t = performance.now(), out = run(sc);
  const worst = Math.max(...out.risk.map((r, i) => Math.abs(r - DATA.expected[name][i])));
  console.log(`${name}: 2040 %${(out.risk.at(-1) * 100).toFixed(1)}, en büyük fark ${worst}, ${(performance.now() - t).toFixed(0)} ms`);
  assert.ok(worst <= 0.0005, `${name} Python ile uyuşmuyor`);
}

for (const [name, sc] of Object.entries(DATA.scenarios)) {
  const risk = c => run({ ...sc, demand_cut: c / 100 }).risk.at(-1), cut = globalThis.leastCut(run, sc);
  console.log(`${name}: en az tasarruf ${cut === null ? "yetmiyor" : "%" + cut}`);
  if (cut === null) assert.ok(risk(40) > 0.2);
  else assert.ok(risk(cut) <= 0.2 && (cut === 0 || risk(cut - 1) > 0.2), `${name} en küçük tasarruf yanlış`);
}
assert.equal(globalThis.leastCut(run, { ...DATA.scenarios.Kuraklaşma, rain_change: -0.4, demand_growth: 0.03 }), null);
assert.equal(globalThis.leastCut(run, { ...DATA.scenarios["Mevcut gidiş"], demand_growth: -0.01, new_source: 400 }), 0);
