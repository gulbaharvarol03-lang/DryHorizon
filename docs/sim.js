// dryhorizon/scenarios.py içindeki run() ve yearly_risk() karşılığı.
globalThis.createSim = function (D) {
  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const pick = bytes(D.pick), noise = bytes(D.noise), dev = bytes(D.dev);
  const [Y0, Y1] = D.years, span = Y1 - Y0 + 1, T = span * 12, N = D.n, CAP = D.capacity;
  const { area, soil_max: smax, et_coef: et, quick: qk } = D.params, R = D.rule;
  const clamp = (x, a, b) => Math.min(Math.max(x, a), b);

  return function simulate(sc) {
    const demand = new Float64Array(T), rainF = new Float64Array(T), petF = new Float64Array(T), extra = new Float64Array(T);
    for (let t = 0; t < T; t++) {
      const y = Y0 + (t / 12 | 0), k = y - D.baseYear, ramp = clamp(k / (2040 - D.baseYear), 0, 1);
      demand[t] = D.demand[t % 12] * (1 + sc.demand_growth) ** k * (1 - sc.demand_cut * clamp(k / 9, 0, 1));
      rainF[t] = 1 + sc.rain_change * ramp;
      petF[t] = 1 + sc.pet_change * ramp;
      extra[t] = y >= sc.source_year ? sc.new_source / 12 : 0;
    }
    let soil0 = smax / 2;
    for (let i = 0; i < 12; i++)
      soil0 = Math.min(Math.max(soil0 + D.warmRain[i] * (1 - qk) - et * D.warmPet[i], 0), smax);

    const vol = new Float32Array(T * N), risk = new Float64Array(span);
    let gap = 0;
    for (let i = 0; i < N; i++) {
      let soil = soil0, s = D.storage0;
      for (let y = 0; y < span; y++) {
        const w = pick[i * span + y] * 12, dv = R.deviations[dev[i * span + y]];
        let low = false;
        for (let m = 0; m < 12; m++) {
          const t = y * 12 + m, rain = D.rain[w + m] * rainF[t], quick = qk * rain;
          const water = Math.max(soil + rain - quick - et * D.pet[w + m] * petF[t], 0);
          soil = Math.min(water, smax);
          const b = noise[i * (T / 2) + (t >> 1)], e = t & 1 ? b & 15 : b >> 4;
          const transfer = clamp(R.base + R.slope * (1 - s / CAP) + dv, 0, R.cap) + extra[t];
          const raw = s + area * (quick + water - soil) + D.residuals[e * 12 + m] + transfer - demand[t];
          s = clamp(raw, 0, CAP);
          if (y === span - 1 && raw < 0) gap -= raw;
          if (s < D.critical * CAP) low = true;
          vol[t * N + i] = s / CAP;
        }
        if (low) risk[y]++;
      }
    }
    const typical = new Float32Array(T), dry = new Float32Array(T);
    for (let t = 0; t < T; t++) {
      const v = vol.subarray(t * N, t * N + N).sort();
      typical[t] = (v[N / 2 - 1] + v[N / 2]) / 2;
      dry[t] = v[N / 10 | 0];
    }
    return { risk: Array.from(risk, r => r / N), gap: gap / N, typical, dry };
  };
};

// 2040 riskini hedefe indiren en küçük tasarruf (tam yüzde, 0-40); yetmezse null.
// Tasarruf arttıkça risk artmadığı için ikiye bölerek aranır.
globalThis.leastCut = function (sim, sc, target = 0.2, max = 40) {
  const ok = c => sim({ ...sc, demand_cut: c / 100 }).risk.at(-1) <= target;
  if (!ok(max)) return null;
  let lo = -1, hi = max;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (ok(mid)) hi = mid; else lo = mid; }
  return hi;
};
