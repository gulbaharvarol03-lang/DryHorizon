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
