"""Aylık su dengesi modeli.

    hacim(t+1) = hacim(t) + akış(yağış, PET) + aktarım(hacim) - tüketim, 0..kapasite

Akış, tek kovalı bir toprak nemi modelinden gelir. Aktarım, Melen gibi havza dışı
kaynakları temsil eder ve ölçülmediği için veriden kestirilir.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import numpy as np
from scipy.optimize import differential_evolution

from .data import ROOT, TOTAL_CAPACITY, load_monthly

TRAIN = ("2011-01", "2018-12")
TEST = ("2019-01", "2023-12")
PARAMS_FILE = ROOT / "data" / "processed" / "params.json"


@dataclass(frozen=True)
class Params:
    area: float        # mm akışı milyon m3'e çeviren etkin havza alanı (/1000 km2)
    soil_max: float    # toprak nemi kapasitesi, mm
    et_coef: float     # gerçek / potansiyel buharlaşma oranı
    quick: float       # yağışın doğrudan akışa geçen payı
    transfer0: float   # sabit aylık aktarım, milyon m3
    transfer1: float   # barajlar boşken eklenen aktarım, milyon m3
    share: float       # aktarımın tüketimle büyüyen payı
    base: float        # payın uygulanmaya başladığı aylık tüketim, milyon m3


_COMMON = [(0.2, 4.0), (20, 300), (0.2, 1.3), (0.0, 0.5)]
# Aktarım varsayımı seçenekleri. Seçim 2019 öncesi veriyle yapılır (bkz. validate.py).
STRUCTURES = {
    "constant": _COMMON + [(0, 80), (0, 80), (0, 0), (0, 0)],
    "share": _COMMON + [(0, 0), (0, 80), (0, 1), (0, 0)],
    "marginal": _COMMON + [(0, 80), (0, 80), (0, 1), (68, 68)],
}
STRUCTURE = "constant"
WARMUP = 24  # ay; toprak nemi başlangıç etkisini siler


def runoff(p: Params, rain, pet, soil0=None):
    """Aylık akış (milyon m3). Son eksen zamandır; önceki eksenler üyelerdir."""
    rain, pet = np.asarray(rain, float), np.asarray(pet, float)
    soil = np.asarray(p.soil_max) / 2 if soil0 is None else soil0
    shape = np.broadcast_shapes(rain.shape[:-1], np.shape(p.soil_max))
    out = np.empty(shape + rain.shape[-1:])
    for t in range(rain.shape[-1]):
        quick = p.quick * rain[..., t]
        water = np.maximum(soil + rain[..., t] - quick - p.et_coef * pet[..., t], 0)
        soil = np.minimum(water, p.soil_max)
        out[..., t] = p.area * (quick + water - soil)
    return out


def step(p: Params, storage, inflow, demand, source_demand=None):
    """Bir ay ilerletir. (yeni hacim, karşılanamayan talep) döndürür.

    source_demand: aktarımın hesaplandığı tüketim. Gelecekte yeni kaynak
    yapılmadığını varsaymak için gerçek tüketimden küçük verilebilir.
    """
    ref = demand if source_demand is None else source_demand
    transfer = (p.transfer0 + p.transfer1 * (1 - storage / TOTAL_CAPACITY)
                + p.share * np.maximum(ref - p.base, 0))
    raw = storage + inflow + transfer - demand
    return np.clip(raw, 0, TOTAL_CAPACITY), np.maximum(-raw, 0)


def simulate(p: Params, storage0, inflow, demand):
    """Ay başı hacimleri; ilk değer storage0, uzunluk n + 1."""
    inflow = np.asarray(inflow)
    s = [np.full(inflow.shape[:-1], float(storage0))]
    for t, d in enumerate(demand):
        s.append(step(p, s[-1], inflow[..., t], d)[0])
    return np.stack(s, axis=-1)


def period(df, span):
    """Dönem girdileri ve n + 1 gözlenmiş ay başı hacmi."""
    part = df.loc[span[0]:span[1]]
    i = df.index.get_loc(part.index[-1])
    return part, np.append(part.storage.to_numpy(), df.storage.iloc[i + 1])


def flow_for(p: Params, df, part):
    """Toprak nemi önceki aylarla ısındırılarak döneme ait akış."""
    a = df.index.get_loc(part.index[0])
    k = min(a, WARMUP)
    rows = slice(a - k, a + len(part))
    return runoff(p, df.rain.to_numpy()[rows], df.pet.to_numpy()[rows])[..., k:]


def fit(df, span=TRAIN, structure: str = STRUCTURE, seed: int = 1) -> Params:
    part, obs = period(df, span)
    demand = part.demand.to_numpy()

    def loss(x):
        p = Params(*x)
        sim = simulate(p, obs[0], flow_for(p, df, part), demand)
        return np.mean((sim[..., 1:] - obs[1:]) ** 2, axis=-1)

    # Parametreler (P, N) dizisi olarak gelir; bütün adaylar birlikte hesaplanır.
    r = differential_evolution(loss, STRUCTURES[structure], seed=seed, maxiter=300,
                               popsize=15, tol=1e-6, vectorized=True,
                               updating="deferred", polish=False)
    return Params(*map(float, r.x))


def one_step_residuals(p: Params, df, span=TRAIN):
    """Gözlenen hacimden başlayan bir aylık tahminlerin hatası (gözlem - model)."""
    part, obs = period(df, span)
    q = flow_for(p, df, part)
    pred, _ = step(p, obs[:-1], q, part.demand.to_numpy())
    return obs[1:] - pred


def metrics(sim, obs):
    err = np.asarray(sim) - np.asarray(obs)
    return {"mae_pct": float(np.abs(err).mean() / TOTAL_CAPACITY * 100),
            "rmse_pct": float(np.sqrt((err ** 2).mean()) / TOTAL_CAPACITY * 100),
            "bias_pct": float(err.mean() / TOTAL_CAPACITY * 100),
            "nse": float(1 - (err ** 2).sum() / ((obs - obs.mean()) ** 2).sum())}


def evaluate(p: Params, df, span):
    """Dönem başından serbest koşu; kıyas: önceki yılların aynı ay ortalaması."""
    part, obs = period(df, span)
    sim = simulate(p, obs[0], flow_for(p, df, part), part.demand.to_numpy())
    past = df.storage[df.index < part.index[0]].dropna()
    clim = past.groupby(past.index.month).mean()
    months = [d.month for d in part.index[1:]] + [part.index[-1].month % 12 + 1]
    return {"model": metrics(sim[1:], obs[1:]),
            "climatology": metrics(clim.loc[months].to_numpy(), obs[1:])}, sim, obs


def save(p: Params):
    PARAMS_FILE.write_text(json.dumps(asdict(p), indent=2), encoding="utf-8")


def load() -> Params:
    return Params(**json.loads(PARAMS_FILE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    data = load_monthly()
    params = fit(data)
    save(params)
    print(params)
    for name, span in (("eğitim", TRAIN), ("test", TEST)):
        print(name, evaluate(params, data, span)[0])
