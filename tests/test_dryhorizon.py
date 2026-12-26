import numpy as np
import pandas as pd
import pytest

from dryhorizon.data import TOTAL_CAPACITY, drop_spikes, fix_occupancy, load_monthly
from dryhorizon.model import Params, load, runoff, simulate, step
from dryhorizon.scenarios import Scenario, load_fits, run, yearly_risk

P = Params(3.0, 100, 0.5, 0.1, 5, 40, 0, 0)


def test_percent_rows_are_scaled_and_day_month_swapped():
    idx = pd.to_datetime(["2023-01-04", "2023-01-04", "2023-04-13"])
    df = pd.DataFrame({"a": [0.35, 60.0, 62.0], "b": [0.30, 1.2, 1.3]}, index=idx)
    out = fix_occupancy(df)
    assert list(out.index) == list(pd.to_datetime(["2023-01-04", "2023-04-01", "2023-04-13"]))
    assert out.a.tolist() == pytest.approx([0.35, 0.60, 0.62])
    assert out.b.iloc[1] == pytest.approx(0.012)


def test_single_day_spike_removed_but_real_rise_kept():
    v = pd.Series(300.0, pd.date_range("2020-01-01", periods=30))
    v.iloc[10] = 600
    v.iloc[20:] = 380
    out = drop_spikes(v)
    assert out.iloc[10] == pytest.approx(300)
    assert out.iloc[25] == 380


def test_monthly_data_is_plausible():
    df = load_monthly()
    assert df.index.is_unique and len(df) == 290
    assert df.storage.dropna().between(0, TOTAL_CAPACITY * 1.01).all()
    assert df.demand["2011":"2023"].between(50, 120).all()


def test_runoff_conserves_water():
    rain, pet = np.full(240, 60.0), np.full(240, 40.0)
    # Denge durumunda akış = alan * (yağış - buharlaşma)
    assert runoff(P, rain, pet)[-1] == pytest.approx(P.area * (60 - 0.5 * 40))


def test_storage_bounds_and_unmet_demand():
    s, u = step(P, np.array([0.0, TOTAL_CAPACITY]), np.array([0.0, 500.0]), 90)
    assert s.tolist() == [0, TOTAL_CAPACITY]
    assert u.tolist() == [pytest.approx(45), 0]


def test_more_demand_never_raises_storage():
    q = np.full(24, 60.0)
    assert (simulate(P, 500, q, [100] * 24) <= simulate(P, 500, q, [80] * 24)).all()


def test_vectorised_fit_path_matches_single_run():
    q = np.random.default_rng(0).uniform(0, 200, (3, 24))
    both = simulate(P, 400, q, [90] * 24)
    assert np.allclose(both[1], simulate(P, 400, q[1], [90] * 24))


def test_scenarios_are_reproducible_and_ordered():
    df, fits = load_monthly(), load_fits()
    m, v, _ = run(df, fits, Scenario(0.014), n=300)
    assert np.array_equal(v, run(df, fits, Scenario(0.014), n=300)[1])
    dry = run(df, fits, Scenario(0.014, -0.2, 0.05), n=300)[1]
    save = run(df, fits, Scenario(0.014, demand_cut=0.2), n=300)[1]
    assert dry[:, -1].mean() < v[:, -1].mean() < save[:, -1].mean()
    assert yearly_risk(m, v).between(0, 1).all()


def test_saved_params_load():
    assert load().area > 0
