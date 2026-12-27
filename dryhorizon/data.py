"""Açık verileri indirir, temizler ve aylık tabloya çevirir."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
EXTERNAL = ROOT / "data" / "external" / "iski.json"
MONTHLY = ROOT / "data" / "processed" / "monthly.csv"

IBB_API = "https://data.ibb.gov.tr/api/3/action/datastore_search"
IBB_RESOURCES = {
    "occupancy": "af0b3902-cfd9-4096-85f7-e2c3017e4f21",
    "rain_demand": "762b802e-c5f9-4175-a5c1-78b892d9764b",
    "reserved": "b68cbdb0-9bf5-474c-91c4-9256c07c4bdf",
}
POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
LAT, LON = 41.1, 28.9

# Azami kullanılabilir hacim, milyon m3. Toplamı (868,683), İBB'nin yayımladığı
# hacim / doluluk oranından bağımsız olarak elde edilen değerle uyuşur.
CAPACITY = {
    "Omerli": 235.371, "Darlik": 107.5, "Elmali": 9.6, "Terkos": 162.241,
    "Alibey": 34.143, "Buyukcekmece": 148.943, "Sazlidere": 88.73,
    "Istrancalar": 6.231, "Kazandere": 17.424, "Pabucdere": 58.5,
}
TOTAL_CAPACITY = sum(CAPACITY.values())


def download(raw: Path = RAW) -> None:
    raw.mkdir(parents=True, exist_ok=True)
    http = requests.Session()
    # İBB sunucusu ara sıra 502 döndürüyor.
    http.mount("https://", HTTPAdapter(max_retries=Retry(
        total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])))
    for name, rid in IBB_RESOURCES.items():
        r = http.get(IBB_API, params={"resource_id": rid, "limit": 32000}, timeout=120)
        r.raise_for_status()
        result = r.json()["result"]
        if len(result["records"]) != result["total"]:
            raise RuntimeError(f"{name}: kayıtların tamamı gelmedi")
        (raw / f"{name}.json").write_text(json.dumps(result["records"]), encoding="utf-8")
    r = http.get(POWER_URL, timeout=180, params={
        "parameters": "PRECTOTCORR,T2M,T2M_MAX,T2M_MIN", "community": "AG",
        "latitude": LAT, "longitude": LON, "start": "20000101", "end": "20261130",
        "format": "JSON"})
    r.raise_for_status()
    (raw / "power.json").write_text(
        json.dumps(r.json()["properties"]["parameter"]), encoding="utf-8")


def fix_occupancy(df: pd.DataFrame) -> pd.DataFrame:
    """Doluluk tablosunu 0-1 ölçeğine ve doğru tarihlere getirir.

    Kaynakta 2023'ün bir bölümü yüzde olarak girilmiş. Bu satırlarda gün <= 12
    ise gün ile ay yer değiştirmiştir (1 Nisan, 4 Ocak görünür).
    """
    df = df.copy()
    percent = (df > 1.6).any(axis=1).to_numpy()
    df[percent] = df[percent] / 100
    df.index = pd.DatetimeIndex([
        d.replace(month=d.day, day=d.month) if p and d.day <= 12 else d
        for d, p in zip(df.index, percent)])
    df = df[~df.index.duplicated()].sort_index()
    return df


def drop_spikes(volume: pd.Series, limit: float = 40.0) -> pd.Series:
    """Komşu günlerin ortancasından `limit` milyon m3'ten çok sapan günleri doldurur."""
    med = volume.rolling(7, center=True, min_periods=3).median()
    return volume.where((volume - med).abs() <= limit).interpolate("time")


def hargreaves_pet(tmean, tmin, tmax, lat: float = LAT):
    """Günlük potansiyel buharlaşma-terleme, mm (Hargreaves-Samani, FAO-56)."""
    doy = tmean.index.day_of_year.to_numpy()
    phi = np.radians(lat)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    dec = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    ws = np.arccos(-np.tan(phi) * np.tan(dec))
    ra = 24 * 60 / np.pi * 0.0820 * dr * (
        ws * np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.sin(ws))
    return 0.0023 * 0.408 * ra * (tmean + 17.8) * np.sqrt((tmax - tmin).clip(lower=0))


def _records(raw: Path, name: str, date: str) -> pd.DataFrame:
    df = pd.DataFrame(json.loads((raw / f"{name}.json").read_text(encoding="utf-8")))
    df = df.drop(columns="_id")
    df[date] = pd.to_datetime(df[date])
    return df.set_index(date).apply(pd.to_numeric)


def daily_volume(raw: Path = RAW) -> pd.Series:
    occ = fix_occupancy(_records(raw, "occupancy", "Tarih"))
    vol = sum(occ[k] * c for k, c in CAPACITY.items())
    vol = vol.reindex(pd.date_range(vol.index[0], vol.index[-1]))
    return drop_spikes(vol.interpolate("time", limit=7))


def external() -> dict:
    """İSKİ'nin yayımladığı aktarım, tüketim ve güncel doluluk değerleri."""
    return json.loads(EXTERNAL.read_text(encoding="utf-8"))


def current_dams() -> pd.DataFrame:
    """26 Aralık 2026'da baraj başına doluluk (%), su ve kapasite (milyon m3).

    İSKİ bazı barajların kapasitesini CAPACITY'deki değerlerden sonra güncellemiş
    (ör. Terkos). Güncel kapasite, yayımlanan su payı ve doluluktan geri hesaplanır;
    toplam neredeyse değişmediği için model CAPACITY'yi kullanmayı sürdürür.
    """
    ext = external()
    occ = pd.Series(ext["dam_occupancy_2026_12_26"])
    water = pd.Series(ext["dam_share_of_water_2026_12_26"]) / 100 * ext["water_2026_12_26"]
    return pd.DataFrame({"occupancy": occ, "water": water, "capacity": water / occ * 100})


def monthly_transfer(ext: dict) -> pd.Series:
    """Melen ve Yeşilçay'dan alınan aylık su. Yalnız yıllık toplam varsa güne göre bölünür."""
    def spread(total, start, end):
        days = pd.Series(1.0, pd.date_range(start, end)).resample("MS").sum()
        return days * total / days.sum()

    parts = [spread(v, f"{y}-01-01", f"{y}-12-31") for y, v in ext["transfer_yearly"].items()]
    parts.append(spread(ext["transfer_2021_first_half"], "2021-01-01", "2021-06-30"))
    # 26 günlük Aralık 2026 tam ay değildir; tabloya alınmaz.
    parts.append(spread(ext["transfer_2026_until_dec26"], "2026-01-01", "2026-12-26")[:-1])
    for y, vals in ext["transfer_monthly"].items():
        parts.append(pd.Series(vals, pd.date_range(f"{y}-01", periods=12, freq="MS"),
                               dtype=float).dropna())
    return pd.concat(parts).sort_index()


def extend_demand(demand: pd.Series, ext: dict) -> pd.Series:
    """2024-2025 yıllık toplamını 2021-2023 mevsimselliğiyle, 2026'yı günlük ortalamayla doldurur."""
    recent = demand["2021":"2023"]
    shape = recent.groupby(recent.index.month).sum() / recent.sum()
    out = demand[:"2023"].copy()
    for y, total in ext["demand_yearly"].items():
        for m in range(1, 13):
            out[pd.Timestamp(int(y), m, 1)] = total * shape[m]
    for m, v in enumerate(ext["demand_daily_mean_2026"], 1):
        ts = pd.Timestamp(2026, m, 1)
        out[ts] = v * ts.days_in_month
    return out


def build_monthly(raw: Path = RAW) -> pd.DataFrame:
    """Aylık tablo. storage ay başındaki hacim; akımlar ay toplamıdır (milyon m3, mm)."""
    vol = daily_volume(raw)
    demand = _records(raw, "rain_demand", "Tarih").iloc[:, -1] / 1e6
    met = pd.DataFrame(json.loads((raw / "power.json").read_text(encoding="utf-8")))
    met.index = pd.to_datetime(met.index)
    met = met.mask(met < -900)
    pet = hargreaves_pet(met.T2M, met.T2M_MIN, met.T2M_MAX)
    first = vol[vol.index.day == 1]
    ext = external()
    # Ay sonu doluluğu, sonraki ayın başı sayılır.
    late = {pd.Timestamp(d) + pd.Timedelta(days=1): v / 100 * TOTAL_CAPACITY
            for d, v in ext["occupancy"].items() if pd.Timestamp(d).is_month_end}
    first = pd.concat([first, pd.Series(late)])
    out = pd.DataFrame({
        "storage": first,
        "demand": extend_demand(demand.resample("MS").sum(), ext),
        "transfer": monthly_transfer(ext),
        "rain": met.PRECTOTCORR.resample("MS").sum(),
        "pet": pet.resample("MS").sum(),
        "temp": met.T2M.resample("MS").mean(),
    })
    out.index.name = "month"
    return out.loc["2000-01":"2026-12"]


def load_monthly() -> pd.DataFrame:
    return pd.read_csv(MONTHLY, index_col="month", parse_dates=True)


if __name__ == "__main__":
    if not (RAW / "power.json").exists():
        download()
    MONTHLY.parent.mkdir(parents=True, exist_ok=True)
    build_monthly().round(4).to_csv(MONTHLY)
    print("yazıldı:", MONTHLY)
