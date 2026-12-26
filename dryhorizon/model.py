"""Aylık su dengesi modeli.

    hacim(t+1) = hacim(t) + akış(yağış, PET) + aktarım - tüketim, 0..kapasite

Akış, tek kovalı bir toprak nemi modelinden gelir. Aktarım, Melen ve Yeşilçay'dan
alınan ölçülmüş sudur; modelde kestirilmez.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

import numpy as np
from scipy.optimize import differential_evolution

from .data import ROOT, TOTAL_CAPACITY, load_monthly

# Aktarım verisi 2014'te başlar.
TRAIN = ("2014-01", "2018-12")
TEST = ("2019-01", "2023-12")
REFIT = ("2014-01", "2023-12")
HOLDOUT = ("2024-02", "2026-11")  # REFIT ile kurulan modelin görmediği dönem
PARAMS_FILE = ROOT / "data" / "processed" / "params.json"
WARMUP = 24  # ay; toprak nemi başlangıç etkisini siler


@dataclass(frozen=True)
class Params:
    area: float      # mm akışı milyon m3'e çeviren etkin havza alanı (/1000 km2)
    soil_max: float  # toprak nemi kapasitesi, mm
    et_coef: float   # gerçek / potansiyel buharlaşma oranı
    quick: float     # yağışın doğrudan akışa geçen payı


BOUNDS = [(0.2, 4.0), (20, 300), (0.2, 1.3), (0.0, 0.5)]


def runoff(p: Params, rain, pet):
    """Aylık akış (milyon m3). Son eksen zamandır; önceki eksenler üyelerdir."""
    rain, pet = np.asarray(rain, float), np.asarray(pet, float)
    soil = np.asarray(p.soil_max) / 2
    shape = np.broadcast_shapes(rain.shape[:-1], np.shape(p.soil_max))
    out = np.empty(shape + rain.shape[-1:])
    for t in range(rain.shape[-1]):
        quick = p.quick * rain[..., t]
        water = np.maximum(soil + rain[..., t] - quick - p.et_coef * pet[..., t], 0)
        soil = np.minimum(water, p.soil_max)
        out[..., t] = p.area * (quick + water - soil)
    return out


def step(storage, inflow, transfer, demand):
    """Bir ay ilerletir. (yeni hacim, karşılanamayan talep) döndürür."""
    raw = storage + inflow + transfer - demand
    return np.clip(raw, 0, TOTAL_CAPACITY), np.maximum(-raw, 0)


def simulate(storage0, inflow, transfer, demand):
    """Ay başı hacimleri; ilk değer storage0, uzunluk n + 1."""
    inflow = np.asarray(inflow)
    s = [np.full(inflow.shape[:-1], float(storage0))]
    for t, (x, d) in enumerate(zip(transfer, demand)):
        s.append(step(s[-1], inflow[..., t], x, d)[0])
    return np.stack(s, axis=-1)


def period(df, span):
    """Dönem girdileri ve n + 1 gözlenmiş ay başı hacmi (eksikler NaN)."""
    part = df.loc[span[0]:span[1]]
    i = df.index.get_loc(part.index[-1])
    return part, np.append(part.storage.to_numpy(), df.storage.iloc[i + 1])


def flow_for(p: Params, df, part):
    """Toprak nemi önceki aylarla ısındırılarak döneme ait akış."""
    a = df.index.get_loc(part.index[0])
    k = min(a, WARMUP)
    rows = slice(a - k, a + len(part))
    return runoff(p, df.rain.to_numpy()[rows], df.pet.to_numpy()[rows])[..., k:]


def fit(df, span=TRAIN, seed: int = 1) -> Params:
    part, obs = period(df, span)
    transfer, demand = part.transfer.to_numpy(), part.demand.to_numpy()
    known = np.flatnonzero(~np.isnan(obs[1:])) + 1

    def loss(x):
        p = Params(*x)
        sim = simulate(obs[0], flow_for(p, df, part), transfer, demand)
        return np.mean((sim[..., known] - obs[known]) ** 2, axis=-1)

    # Parametreler (P, N) dizisi olarak gelir; bütün adaylar birlikte hesaplanır.
    r = differential_evolution(loss, BOUNDS, seed=seed, maxiter=300, popsize=20,
                               tol=1e-6, vectorized=True, updating="deferred", polish=False)
    return Params(*map(float, r.x))


def one_step_residuals(p: Params, df, span=REFIT):
    """Gözlenen hacimden başlayan bir aylık tahminlerin hatası (gözlem - model)."""
    part, obs = period(df, span)
    pred, _ = step(obs[:-1], flow_for(p, df, part),
                   part.transfer.to_numpy(), part.demand.to_numpy())
    return obs[1:] - pred


def metrics(sim, obs):
    sim, obs = np.asarray(sim), np.asarray(obs)
    ok = ~np.isnan(obs)
    err, obs = sim[ok] - obs[ok], obs[ok]
    return {"n": int(ok.sum()),
            "mae_pct": float(np.abs(err).mean() / TOTAL_CAPACITY * 100),
            "bias_pct": float(err.mean() / TOTAL_CAPACITY * 100),
            "nse": float(1 - (err ** 2).sum() / ((obs - obs.mean()) ** 2).sum())}


def evaluate(p: Params, df, span):
    """Dönem başından serbest koşu; kıyas: önceki yılların aynı ay ortalaması."""
    part, obs = period(df, span)
    sim = simulate(obs[0], flow_for(p, df, part),
                   part.transfer.to_numpy(), part.demand.to_numpy())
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
