"""Bağımsız dönem sınamaları.

Hava, aktarım ve tüketim gözlemdir; yani bunlar girdi tahmini hatasını içermeyen
geriye dönük benzetimlerdir.
"""
import numpy as np

from .data import TOTAL_CAPACITY, external, load_monthly
from .model import HOLDOUT, REFIT, TEST, TRAIN, evaluate, fit, metrics


def rolling(df, years):
    """Her yıl, yalnızca önceki yıllarla kurulan modelin birleşik 12 aylık başarısı."""
    sims, obss, clims = [], [], []
    for y in years:
        p = fit(df, ("2014-01", f"{y - 1}-12"))
        res, sim, obs = evaluate(p, df, (f"{y}-01", f"{y}-12"))
        sims.append(sim[1:])
        obss.append(obs[1:])
        clims.append(res["climatology"]["mae_pct"])
    return metrics(np.concatenate(sims), np.concatenate(obss)), float(np.mean(clims))


def december_checks(sim, start="2024-02"):
    """26 Aralık gözlemleri; model değeri ay başları arasında doğrusal ara değerdir."""
    y0, m0 = map(int, start.split("-"))
    for day in ("2024-12-26", "2025-12-26"):
        i = (int(day[:4]) - y0) * 12 + 12 - m0
        yield day, (sim[i] + (sim[i + 1] - sim[i]) * 25 / 31) / TOTAL_CAPACITY * 100, \
            external()["occupancy"][day]


if __name__ == "__main__":
    df = load_monthly()
    p = fit(df, TRAIN)
    print("eğitim 2014-2018    ", evaluate(p, df, TRAIN)[0])
    print("sınama 2019-2023    ", evaluate(p, df, TEST)[0])
    print("sınama 2019-23 12 ay", rolling(df, range(2019, 2024)))
    q = fit(df, REFIT)
    res, sim, _ = evaluate(q, df, HOLDOUT)
    print("son sınama 2024-2026", res, q)
    for row in december_checks(sim):
        print("  %s model %%%.1f gözlem %%%.1f" % row)
