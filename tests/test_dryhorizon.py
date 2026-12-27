import json

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dryhorizon.data import (CAPACITY, ROOT, TOTAL_CAPACITY, current_dams, drop_spikes, external,
                             fix_occupancy, load_monthly, monthly_transfer)
from dryhorizon.model import Params, load, runoff, simulate, step
from dryhorizon.scenarios import Scenario, load_fit, run, transfer_rule, yearly_risk

P = Params(3.0, 100, 0.5, 0.1)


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
    assert df.index.is_unique and len(df) == 324
    assert df.storage.dropna().between(0, TOTAL_CAPACITY * 1.01).all()
    assert df.demand["2011":"2026"].between(50, 120).all()


def test_runoff_conserves_water():
    rain, pet = np.full(240, 60.0), np.full(240, 40.0)
    # Denge durumunda akış = alan * (yağış - buharlaşma)
    assert runoff(P, rain, pet)[-1] == pytest.approx(P.area * (60 - 0.5 * 40))


def test_storage_bounds_and_unmet_demand():
    s, u = step(np.array([0.0, TOTAL_CAPACITY]), np.array([0.0, 500.0]), 45, 90)
    assert s.tolist() == [0, TOTAL_CAPACITY]
    assert u.tolist() == [pytest.approx(45), 0]


def test_more_demand_never_raises_storage():
    q = np.full(24, 60.0)
    assert (simulate(500, q, [20] * 24, [100] * 24) <= simulate(500, q, [20] * 24, [80] * 24)).all()


def test_vectorised_fit_path_matches_single_run():
    q = np.random.default_rng(0).uniform(0, 200, (3, 24))
    both = simulate(400, q, [20] * 24, [90] * 24)
    assert np.allclose(both[1], simulate(400, q[1], [20] * 24, [90] * 24))


def test_scenarios_are_reproducible_and_ordered():
    df, fits = load_monthly(), load_fit()
    m, v, _ = run(df, fits, Scenario(0.014), n=300)
    assert np.array_equal(v, run(df, fits, Scenario(0.014), n=300)[1])
    dry = run(df, fits, Scenario(0.014, -0.2, 0.05), n=300)[1]
    save = run(df, fits, Scenario(0.014, demand_cut=0.2), n=300)[1]
    assert dry[:, -1].mean() < v[:, -1].mean() < save[:, -1].mean()
    assert yearly_risk(m, v).between(0, 1).all()


def test_transfer_totals_match_published_values():
    t = monthly_transfer(external())
    y = t.groupby(t.index.year).sum()
    assert t.index.is_unique and len(t) == 13 * 12 - 1
    assert y[2020] == pytest.approx(503.33)
    assert y[2021] == pytest.approx(358.56 + 262.556, abs=0.01)
    assert y[2023] == pytest.approx(748.654, abs=0.01)


def test_transfer_rises_when_reservoirs_empty():
    rule = transfer_rule(load_monthly())
    assert rule.slope > 0 and rule.cap == pytest.approx(748.654 / 12, abs=0.01)


def test_saved_params_load():
    assert load().area > 0


def test_new_source_only_helps_after_it_starts():
    df, p = load_monthly(), load_fit()
    m, a, _ = run(df, p, Scenario(0.012), n=300)
    _, b, _ = run(df, p, Scenario(0.012, new_source=150, source_year=2032), n=300)
    k = (m.year < 2032).sum()
    assert np.array_equal(a[:, :k + 1], b[:, :k + 1])
    assert b[:, -1].mean() > a[:, -1].mean()


def test_dam_values_match_published_total():
    dams = current_dams()
    assert dams.water.sum() == pytest.approx(640.84, abs=0.2)
    # Geri hesaplanan kapasite toplamı, modelin kullandığı toplamla uyuşmalı.
    assert dams.capacity.sum() == pytest.approx(TOTAL_CAPACITY, rel=0.005)
    shapes = json.loads((ROOT / "data/external/dams.geojson").read_text(encoding="utf-8"))
    assert {f["id"] for f in shapes["features"]} == set(CAPACITY)


def test_app_runs_and_reacts_to_new_source():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    own = lambda: int(app.dataframe[0].value.set_index("Senaryo")
                      .loc["Kendi senaryom", "2040 riski"].strip("%"))
    before = own()
    app.sidebar.slider[4].set_value(300).run()
    assert not app.exception and own() < before
    app.multiselect[0].set_value([]).run()
    assert not app.exception
