"""2027-2040 Monte Carlo senaryoları.

Belirsizlik kaynakları: geçmiş yılların havası (yıl blokları halinde yeniden
örneklenir), modelin aylık hatası ve aktarım kuralının yıllık sapması.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .data import ROOT, TOTAL_CAPACITY, external, load_monthly
from .model import Params, fit, one_step_residuals, runoff, step

START, END = "2027-01", "2040-12"
BASE_YEAR = 2026
FULL = ("2014-01", "2026-11")
TRANSFER_YEARS = (2019, 2020, 2021, 2022, 2023, 2026)  # hacmi ve aktarımı bilinen yıllar
CRITICAL = 0.20  # kritik doluluk; resmî bir eşik değil, proje varsayımıdır
FIT_FILE = ROOT / "data" / "processed" / "projection_params.json"
RISK_FILE = ROOT / "data" / "processed" / "risk.csv"


@dataclass(frozen=True)
class Scenario:
    demand_growth: float         # yıllık tüketim artışı
    rain_change: float = 0.0     # 2040'taki yağış değişimi
    pet_change: float = 0.0      # 2040'taki PET değişimi
    demand_cut: float = 0.0      # 2035'e kadar kademeli tasarruf / kayıp azaltma
    new_source: float = 0.0      # eklenen yeni kaynak, milyon m3/yıl
    source_year: int = 2030      # yeni kaynağın devreye girdiği yıl


@dataclass(frozen=True)
class TransferRule:
    """Aylık aktarım = base + slope * boşluk + yıllık sapma; 0..cap."""
    base: float
    slope: float
    cap: float
    deviations: tuple


def transfer_rule(df) -> TransferRule:
    """Barajlar boşaldıkça artan aktarımı yıllık ortalamalardan kestirir.

    cap, bugüne kadarki en yüksek yıllık ortalamadır: yeni hat yapılmadığı varsayılır.
    """
    known = df[df.index.year.isin(TRANSFER_YEARS)].dropna(subset=["storage", "transfer"])
    y = known.groupby(known.index.year)[["storage", "transfer"]].mean()
    deficit = 1 - y.storage / TOTAL_CAPACITY
    slope, base = np.polyfit(deficit, y.transfer, 1)
    dev = y.transfer - (base + slope * deficit)
    return TransferRule(float(base), float(slope), float(y.transfer.max()), tuple(dev))


def recent_growth(df) -> float:
    """2018-2026 yıllık bileşik tüketim artışı."""
    y = df.demand.groupby(df.index.year).sum()
    return float((y[2026] / y[2018]) ** (1 / 8) - 1)


def default_scenarios(df) -> dict[str, Scenario]:
    g = recent_growth(df)
    return {
        "Mevcut gidiş": Scenario(g),
        "Kuraklaşma": Scenario(g, rain_change=-0.15, pet_change=0.05),
        "Tasarruf": Scenario(g, demand_cut=0.20),
        "Kuraklaşma + tasarruf": Scenario(g, -0.15, 0.05, 0.20),
        "Yeni kaynak": Scenario(g, new_source=150, source_year=2030),
    }


def run(df, p: Params, sc: Scenario, n: int = 2000, seed: int = 7,
        start: str = START, end: str = END, demand=None, storage0=None):
    """(aylar, hacim[n, ay + 1], karşılanamayan[n, ay]) döndürür.

    demand verilirse senaryo tüketimi yerine o kullanılır (geriye dönük kontrol).
    """
    rng = np.random.default_rng(seed)
    rule = transfer_rule(df)
    months = pd.date_range(start, end, freq="MS")
    year, mon = months.year.to_numpy(), months.month.to_numpy()
    span = year[-1] - year[0] + 1
    full = df.loc["2000":"2025"]
    rain_y = full.rain.to_numpy().reshape(-1, 12)
    pet_y = full.pet.to_numpy().reshape(-1, 12)

    if demand is None:
        base = df.demand[str(BASE_YEAR)].to_numpy()
        demand = (base[mon - 1] * (1.0 + sc.demand_growth) ** (year - BASE_YEAR)
                  * (1 - sc.demand_cut * np.clip((year - BASE_YEAR) / 9, 0, 1)))
    demand = np.asarray(demand)
    ramp = np.clip((year - BASE_YEAR) / (2040 - BASE_YEAR), 0, 1)
    if storage0 is None:
        # Eldeki en güncel gözlem: 26 Aralık 2026.
        storage0 = external()["occupancy"]["2026-12-26"] / 100 * TOTAL_CAPACITY

    # Önceki 12 ay toprak nemini ısındırır; eksik ay o ayın ortalamasıyla dolar.
    warm = df.reindex(pd.date_range(end=months[0], periods=13, freq="MS")[:-1])[["rain", "pet"]]
    normal = full.groupby(full.index.month)[["rain", "pet"]].mean()
    warm = warm.fillna(normal.loc[warm.index.month].set_index(warm.index))

    col = year - year[0]
    pick = rng.integers(0, len(rain_y), (n, span))[:, col]
    tile = lambda a: np.tile(a, (n, 1))
    q = runoff(p, np.hstack([tile(warm.rain), rain_y[pick, mon - 1] * (1 + sc.rain_change * ramp)]),
               np.hstack([tile(warm.pet), pet_y[pick, mon - 1] * (1 + sc.pet_change * ramp)]))
    q = q[:, len(warm):]
    res = one_step_residuals(p, df).reshape(-1, 12)
    noise = res[rng.integers(0, len(res), (n, len(months))), mon - 1]
    dev = rng.choice(np.array(rule.deviations), (n, span))[:, col]

    # Yeni kaynak yıl boyunca eşit gelir ve mevcut aktarımın üst sınırına eklenir.
    extra = np.where(year >= sc.source_year, sc.new_source / 12, 0.0)

    s = np.full(n, float(storage0))
    volumes, unmet = [s], []
    for t in range(len(months)):
        transfer = np.clip(rule.base + rule.slope * (1 - s / TOTAL_CAPACITY) + dev[:, t],
                           0, rule.cap) + extra[t]
        s, u = step(s, q[:, t] + noise[:, t], transfer, demand[t])
        volumes.append(s)
        unmet.append(u)
    return months, np.stack(volumes, 1), np.stack(unmet, 1)


def yearly_risk(months, volume):
    """Her yıl, ay sonu doluluğun en az bir kez kritik seviyenin altına inme olasılığı."""
    low = volume[:, 1:] < CRITICAL * TOTAL_CAPACITY
    years = months.year.to_numpy()
    return pd.Series({y: low[:, years == y].any(axis=1).mean() for y in np.unique(years)})


def calibration(df, p, start="2019-01", end="2026-11"):
    """Monte Carlo'yu geçmişten başlatıp gözlemle karşılaştırır.

    Parametreler bu dönemi de gördüğü için bağımsız bir sınama değildir; risk
    olasılıklarının makul ölçekte olup olmadığını gösterir.
    """
    m, v, _ = run(df, p, Scenario(0), start=start, end=end,
                  demand=df.demand[start:end], storage0=df.storage[start].iloc[0])
    i = df.index.get_loc(m[0])
    obs = df.storage.to_numpy()[i + 1:i + 1 + len(m)]
    ok = ~np.isnan(obs)
    lo, hi = np.quantile(v[:, 1:], [0.05, 0.95], axis=0)
    return {"band90_coverage": float(((obs >= lo) & (obs <= hi))[ok].mean()),
            "expected_critical_years": float(yearly_risk(m, v).sum()),
            "observed_critical_years": int(yearly_risk(m, np.r_[np.nan, obs][None]).sum())}


def load_fit() -> Params:
    return Params(**json.loads(FIT_FILE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    df = load_monthly()
    p = fit(df, FULL)
    FIT_FILE.write_text(json.dumps(asdict(p), indent=2), encoding="utf-8")
    print(p, transfer_rule(df), f"tüketim artışı {recent_growth(df):.4f}", sep="\n")
    print("kalibrasyon", calibration(df, p))
    risk = {}
    for name, sc in default_scenarios(df).items():
        m, v, u = run(df, p, sc)
        risk[name] = yearly_risk(m, v)
        print(f"{name}: 2030 %{risk[name][2030] * 100:.0f}, 2040 %{risk[name][2040] * 100:.0f}; "
              f"2040 karşılanamayan {u[:, -12:].sum(1).mean():.0f} milyon m3")
    table = pd.DataFrame(risk).rename_axis("year")
    table.round(4).to_csv(RISK_FILE)
    print(table.round(2))
