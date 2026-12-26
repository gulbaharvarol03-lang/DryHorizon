"""Aktarım varsayımını seçer ve bağımsız dönemde sınar.

Seçim: 2015-2018 için her yıl, yalnızca önceki yıllarla kurulan modelin 12 aylık
hatası. Sınama: 2019-2023. Hava ve tüketim gözlemdir; yani bu, hava tahmini
hatasını içermeyen bir geriye dönük benzetimdir.
"""
import numpy as np

from .data import load_monthly
from .model import STRUCTURES, TEST, TRAIN, evaluate, fit, metrics


def rolling(df, structure, years):
    """Her yıl yeniden kurulan modelin birleşik 12 aylık başarısı."""
    sims, obss, clims = [], [], []
    for y in years:
        p = fit(df, ("2011-01", f"{y - 1}-12"), structure)
        res, sim, obs = evaluate(p, df, (f"{y}-01", f"{y}-12"))
        sims.append(sim[1:])
        obss.append(obs[1:])
        clims.append(res["climatology"]["mae_pct"])
    out = metrics(np.concatenate(sims), np.concatenate(obss))
    out["climatology_mae_pct"] = float(np.mean(clims))
    return out


if __name__ == "__main__":
    df = load_monthly()
    for name in STRUCTURES:
        show = lambda m: {k: round(v, 2) for k, v in m.items()}
        print(f"== {name}")
        print("  seçim 2015-2018, 12 ay :", show(rolling(df, name, range(2015, 2019))))
        print("  sınama 2019-2023, 12 ay:", show(rolling(df, name, range(2019, 2024))))
        p = fit(df, TRAIN, name)
        print("  sınama 5 yıl kesintisiz:", show(evaluate(p, df, TEST)[0]["model"]))
        print("  ", p)
