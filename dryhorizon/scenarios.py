"""2040'a kadar Monte Carlo senaryoları.

Belirsizlik kaynakları: geçmiş yılların havası (yıl blokları halinde yeniden
örneklenir), modelin aylık hatası ve aktarım varsayımı (üyelerin yarısı sabit,
yarısı tüketimle büyüyen aktarım kullanır).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .data import ROOT, TOTAL_CAPACITY, load_monthly
from .model import Params, fit, one_step_residuals, runoff, step

START, END = "2024-02", "2040-12"
FULL = ("2011-01", "2023-12")
CRITICAL = 0.20  # kritik doluluk; resmî bir eşik değil, proje varsayımıdır
FITS_FILE = ROOT / "data" / "processed" / "projection_params.json"
RISK_FILE = ROOT / "data" / "processed" / "risk.csv"


@dataclass(frozen=True)
class Scenario:
    demand_growth: float         # yıllık tüketim artışı
    rain_change: float = 0.0     # 2040'taki yağış değişimi
    pet_change: float = 0.0      # 2040'taki PET değişimi
    demand_cut: float = 0.0      # 2035'e kadar kademeli tasarruf / kayıp azaltma


def recent_growth(df) -> float:
    """2018-2023 yıllık bileşik tüketim artışı."""
    y = df.demand["2018":"2023"].groupby(lambda d: d.year).sum()
    return float((y[2023] / y[2018]) ** (1 / 5) - 1)


def default_scenarios(df) -> dict[str, Scenario]:
    g = recent_growth(df)
    return {
        "Mevcut gidiş": Scenario(g),
        "Kuraklaşma": Scenario(g, rain_change=-0.15, pet_change=0.05),
        "Tasarruf": Scenario(g, demand_cut=0.20),
        "Kuraklaşma + tasarruf": Scenario(g, -0.15, 0.05, 0.20),
    }


def run(df, fits: list[Params], sc: Scenario, n: int = 2000, seed: int = 7,
        start: str = START, end: str = END, demand=None):
    """(aylar, hacim[n, ay + 1], karşılanamayan[n, ay]) döndürür.

    demand verilirse senaryo tüketimi yerine o kullanılır (geriye dönük kontrol).
    """
    rng = np.random.default_rng(seed)
    months = pd.date_range(start, end, freq="MS")
    year, mon = months.year.to_numpy(), months.month.to_numpy()
    full = df.loc["2000":"2023"]
    rain_y = full.rain.to_numpy().reshape(-1, 12)
    pet_y = full.pet.to_numpy().reshape(-1, 12)
    base = df.demand["2023"].to_numpy()

    given = demand
    demand = (base[mon - 1] * (1.0 + sc.demand_growth) ** (year - 2023)
              * (1 - sc.demand_cut * np.clip((year - 2024) / 11, 0, 1)))
    ramp = np.clip((year - 2023) / (2040 - 2023), 0, 1)
    # Yeni kaynak yapılmadığı varsayılır: aktarım 2023 tüketimine göre sınırlı.
    source = np.minimum(demand, base[mon - 1])
    if given is not None:
        demand = source = np.asarray(given)

    volumes, unmet = [], []
    for p, size in zip(fits, np.diff(np.linspace(0, n, len(fits) + 1).astype(int))):
        # Bir önceki yıl toprak nemini ısındırmak için gözlemden eklenir.
        pick = rng.integers(0, len(rain_y), (size, year[-1] - year[0] + 1))
        col = year - year[0]
        rain = rain_y[pick[:, col], mon - 1] * (1 + sc.rain_change * ramp)
        pet = pet_y[pick[:, col], mon - 1] * (1 + sc.pet_change * ramp)
        warm = df.loc[:months[0] - pd.DateOffset(months=1)].tail(13)
        tile = lambda a: np.tile(a, (size, 1))
        q = runoff(p, np.hstack([tile(warm.rain), rain]),
                   np.hstack([tile(warm.pet), pet]))[:, len(warm):]
        # Son 8 yılın hataları: güncel altyapıyı en iyi bunlar temsil eder.
        res = one_step_residuals(p, df, ("2016-01", "2023-12")).reshape(-1, 12)
        noise = res[rng.integers(0, len(res), (size, len(months))), mon - 1]
        s = np.full(size, df.storage[start].iloc[0])
        vs, us = [s], []
        for t in range(len(months)):
            s, u = step(p, s, q[:, t] + noise[:, t], demand[t], source[t])
            vs.append(s)
            us.append(u)
        volumes.append(np.stack(vs, 1))
        unmet.append(np.stack(us, 1))
    return months, np.vstack(volumes), np.vstack(unmet)


def yearly_risk(months, volume):
    """Her yıl, ay sonu doluluğun en az bir kez kritik seviyenin altına inme olasılığı."""
    low = volume[:, 1:] < CRITICAL * TOTAL_CAPACITY
    years = months.year.to_numpy()
    return pd.Series({y: low[:, years == y].any(axis=1).mean() for y in np.unique(years)})


def calibration(df, fits, start="2016-01", end="2023-12"):
    """Monte Carlo'yu geçmişten başlatıp gözlemle karşılaştırır.

    Parametreler bu dönemi de gördüğü için bağımsız bir sınama değildir; risk
    olasılıklarının makul ölçekte olup olmadığını gösterir.
    """
    m, v, _ = run(df, fits, Scenario(0), start=start, end=end,
                  demand=df.demand[start:end])
    i = df.index.get_loc(m[0])
    obs = df.storage.to_numpy()[i + 1:i + 1 + len(m)]
    lo, hi = np.quantile(v[:, 1:], [0.05, 0.95], axis=0)
    return {"band90_coverage": float(((obs >= lo) & (obs <= hi)).mean()),
            "expected_critical_years": float(yearly_risk(m, v).sum()),
            "observed_critical_years": int(yearly_risk(m, np.r_[np.nan, obs][None]).sum())}


def load_fits() -> list[Params]:
    return [Params(**d) for d in json.loads(FITS_FILE.read_text(encoding="utf-8"))]


if __name__ == "__main__":
    df = load_monthly()
    fits = [fit(df, FULL, s) for s in ("constant", "marginal")]
    FITS_FILE.write_text(json.dumps([asdict(p) for p in fits], indent=2), encoding="utf-8")
    print(*fits, sep="\n")
    print("kalibrasyon", calibration(df, fits))
    risk = {}
    for name, sc in default_scenarios(df).items():
        m, v, u = run(df, fits, sc)
        risk[name] = yearly_risk(m, v)
        half = len(v) // 2
        print(f"{name}: 2040 risk %{risk[name][2040] * 100:.0f} "
              f"(sabit %{yearly_risk(m, v[:half])[2040] * 100:.0f}, "
              f"büyüyen %{yearly_risk(m, v[half:])[2040] * 100:.0f}); "
              f"2040 karşılanamayan {u[:, -12:].sum(1).mean():.0f} milyon m3")
    table = pd.DataFrame(risk).rename_axis("year")
    table.round(4).to_csv(RISK_FILE)
    print(table.round(2))
