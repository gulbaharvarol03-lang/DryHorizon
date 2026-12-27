"""Web arayüzünün verisini üretir: docs/data.js

Tarayıcıdaki simülasyon Python'dakiyle aynı rastgele çekilişleri kullanır; böylece
iki taraf aynı senaryoda aynı sonucu verir (bkz. tests/web_sim.test.mjs).
"""
import base64
import json
from dataclasses import asdict

import numpy as np
import pandas as pd

from .data import ROOT, TOTAL_CAPACITY, current_dams, external, load_monthly
from .model import one_step_residuals
from .scenarios import (BASE_YEAR, CRITICAL, END, START, default_scenarios, load_fit,
                        recent_growth, run, transfer_rule, yearly_risk)

N, SEED = 2000, 7
NAMES = {"Omerli": "Ömerli", "Darlik": "Darlık", "Elmali": "Elmalı",
         "Buyukcekmece": "Büyükçekmece", "Sazlidere": "Sazlıdere", "Pabucdere": "Pabuçdere"}


def lake_path(geometry):
    """Göl sınırını 100 birimlik kutuya sığan SVG yoluna çevirir."""
    rings = [np.array(poly[0]) for poly in geometry["coordinates"]]
    # Istrancalar birbirinden uzak göletlerdir; şekil olarak en büyüğü çizilir.
    ring = max(rings, key=lambda r: np.ptp(r[:, 0]) * np.ptp(r[:, 1]))
    xy = np.column_stack([ring[:, 0] * np.cos(np.radians(41.2)), -ring[:, 1]])
    xy = (xy - xy.min(0)) / np.ptp(xy, axis=0).max() * 100
    w, h = np.ptp(xy, axis=0)
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in xy) + "Z", round(w, 1), round(h, 1)


def build():
    df, p = load_monthly(), load_fit()
    rule = transfer_rule(df)
    months = pd.date_range(START, END, freq="MS")
    span = months[-1].year - months[0].year + 1
    full = df.loc["2000":"2025"]
    res = one_step_residuals(p, df).reshape(-1, 12)
    # scenarios.run ile aynı sırada çekilir.
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(full) // 12, (N, span))
    noise = rng.integers(0, len(res), (N, len(months)))
    dev = rng.choice(np.arange(len(rule.deviations)), (N, span))
    b64 = lambda a: base64.b64encode(a.astype(np.uint8).tobytes()).decode()
    packed = noise[:, ::2] * 16 + noise[:, 1::2]

    normal = full.groupby(full.index.month)[["rain", "pet"]].mean()
    warm = df.reindex(pd.date_range(end=months[0], periods=13, freq="MS")[:-1])[["rain", "pet"]]
    warm = warm.fillna(normal.loc[warm.index.month].set_index(warm.index))
    scen = default_scenarios(df)
    shapes = json.loads((ROOT / "data/external/dams.geojson").read_text(encoding="utf-8"))
    dams = current_dams()
    lakes = []
    for f in shapes["features"]:
        path, w, h = lake_path(f["geometry"])
        d = dams.loc[f["id"]]
        lakes.append({"name": NAMES.get(f["id"], f["id"]), "path": path, "w": w, "h": h,
                      "occ": d.occupancy, "water": round(d.water, 1), "cap": round(d.capacity, 1)})
    r = lambda a: np.asarray(a).tolist()
    return {
        "n": N, "years": [int(months[0].year), int(months[-1].year)], "baseYear": BASE_YEAR,
        "capacity": TOTAL_CAPACITY, "critical": CRITICAL, "params": asdict(p),
        "rule": {**asdict(rule), "deviations": r(rule.deviations)},
        "storage0": external()["occupancy"]["2026-12-26"] / 100 * TOTAL_CAPACITY,
        "growth": recent_growth(df), "demand": r(df.demand[str(BASE_YEAR)]),
        "rain": r(full.rain), "pet": r(full.pet), "warmRain": r(warm.rain), "warmPet": r(warm.pet),
        "residuals": r(res.ravel()), "pick": b64(pick), "noise": b64(packed), "dev": b64(dev),
        "scenarios": {k: asdict(s) for k, s in scen.items()}, "lakes": lakes,
        "expected": {k: r(yearly_risk(*run(df, p, s, n=N, seed=SEED)[:2])) for k, s in scen.items()},
    }


if __name__ == "__main__":
    out = ROOT / "docs" / "data.js"
    out.write_text("globalThis.DATA = " + json.dumps(build(), ensure_ascii=False) + ";\n",
                   encoding="utf-8")
    print("yazıldı:", out, out.stat().st_size // 1024, "KB")
