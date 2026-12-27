"""DryHorizon paneli: streamlit run app.py"""
import json

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dryhorizon.data import ROOT, TOTAL_CAPACITY, current_dams, load_monthly
from dryhorizon.scenarios import (CRITICAL, Scenario, default_scenarios, load_fit,
                                  recent_growth, run, yearly_risk)

OWN = "Kendi senaryom"
# Renk senaryoya aittir, seçime göre değişmez.
STYLE = {
    "Mevcut gidiş": ("#257de0", "solid"), "Kuraklaşma": ("#f47230", "solid"),
    "Tasarruf": ("#00b894", "dash"), "Kuraklaşma + tasarruf": ("#f2a600", "dash"),
    "Yeni kaynak": ("#ee7fac", "dot"), OWN: ("#6a4ce2", "solid"),
}
DAM_NAMES = {
    "Omerli": "Ömerli", "Darlik": "Darlık", "Elmali": "Elmalı", "Terkos": "Terkos",
    "Alibey": "Alibey", "Buyukcekmece": "Büyükçekmece", "Sazlidere": "Sazlıdere",
    "Istrancalar": "Istrancalar", "Kazandere": "Kazandere", "Pabucdere": "Pabuçdere",
}

st.set_page_config(page_title="DryHorizon", layout="wide")


@st.cache_data
def monthly():
    return load_monthly()


@st.cache_data
def dam_shapes():
    return json.loads((ROOT / "data/external/dams.geojson").read_text(encoding="utf-8"))


@st.cache_data(max_entries=60, show_spinner="Simülasyon çalışıyor…")
def simulate(sc: Scenario):
    m, v, u = run(monthly(), load_fit(), sc)
    q = np.quantile(v[:, 1:] / TOTAL_CAPACITY, [0.05, 0.5, 0.95], axis=0)
    return m, q, yearly_risk(m, v), float(u[:, -12:].sum(axis=1).mean())


def pct(x):
    return f"%{x * 100:.0f}"


def risk_chart(names, results):
    fig = go.Figure()
    for name in names:
        color, dash = STYLE[name]
        r = results[name][2]
        fig.add_scatter(x=r.index, y=r, name=name, line=dict(color=color, dash=dash, width=2.5),
                        hovertemplate="%{y:.0%}")
    fig.update_layout(hovermode="x unified", height=400, margin=dict(t=20, b=10),
                      legend=dict(orientation="h", y=1.12),
                      xaxis=dict(dtick=1, title=None),
                      yaxis=dict(tickformat=".0%", range=[0, 1.02], title=None))
    return fig


def band_chart(name, result):
    months, q = result[0], result[1]
    # q ay sonudur.
    x = months + pd.offsets.MonthEnd(0)
    fig = go.Figure()
    fig.add_scatter(x=x, y=q[2], line_width=0, showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=x, y=q[0], line_width=0, fill="tonexty", name="%90 aralık",
                    fillcolor="rgba(37,125,224,.18)", hoverinfo="skip")
    fig.add_scatter(x=x, y=q[1], line=dict(color="#257de0", width=2), name="Ortanca",
                    hovertemplate="%{y:.0%}")
    fig.add_hline(y=CRITICAL, line=dict(color="#dc3c3d", width=1),
                  annotation_text="Kritik seviye (%20)", annotation_position="bottom left")
    fig.update_layout(hovermode="x unified", height=380, margin=dict(t=20, b=10),
                      legend=dict(orientation="h", y=1.12),
                      yaxis=dict(tickformat=".0%", range=[0, 1.02], title=None))
    return fig


def dam_table():
    centers = {}
    for f in dam_shapes()["features"]:
        pts = np.array([p for poly in f["geometry"]["coordinates"] for p in poly[0]])
        centers[f["id"]] = (pts.min(0) + pts.max(0)) / 2
    return pd.DataFrame([{
        "id": k, "Baraj": DAM_NAMES[k], "Doluluk (%)": d.occupancy, "Su (milyon m³)": d.water,
        "Kapasite (milyon m³)": d.capacity, "lon": centers[k][0], "lat": centers[k][1],
    } for k, d in current_dams().iterrows()])


def dam_map(t):
    scale = [[0, "#cce3fd"], [1, "#0f4a96"]]
    hover = ("<b>%{customdata[0]}</b><br>Doluluk %{customdata[1]:.0f}%<br>"
             "Su %{customdata[2]:.0f} / %{customdata[3]:.0f} milyon m³<extra></extra>")
    custom = t[["Baraj", "Doluluk (%)", "Su (milyon m³)", "Kapasite (milyon m³)"]]
    fig = go.Figure()
    fig.add_choroplethmap(geojson=dam_shapes(), locations=t["id"], z=t["Doluluk (%)"],
                          zmin=0, zmax=100, colorscale=scale, marker_line_color="#0f4a96",
                          marker_line_width=1, customdata=custom, hovertemplate=hover,
                          colorbar=dict(title="Doluluk %", thickness=12))
    # Küçük göller uzaktan görünmediği için her baraja aynı renkte bir işaret konur.
    fig.add_scattermap(lon=t.lon, lat=t.lat, mode="markers", showlegend=False,
                       marker=dict(size=19, color="#0f4a96"), hoverinfo="skip")
    # Yakın barajların adları çakışmasın diye konuma göre ayrı katman çizilir.
    place = t["id"].map({"Kazandere": "top right", "Istrancalar": "top right",
                         "Pabucdere": "middle right", "Buyukcekmece": "bottom center",
                         "Elmali": "bottom center"}).fillna("top center")
    for position, g in t.groupby(place):
        fig.add_scattermap(
            lon=g.lon, lat=g.lat, mode="markers+text", showlegend=False,
            text=[f"{b} %{o:.0f}" for b, o in zip(g["Baraj"], g["Doluluk (%)"])],
            textposition=position, textfont=dict(size=12, color="#191919"),
            marker=dict(size=16, color=g["Doluluk (%)"], cmin=0, cmax=100, colorscale=scale),
            customdata=custom.loc[g.index], hovertemplate=hover)
    fig.update_layout(height=480, margin=dict(l=0, r=0, t=0, b=0),
                      map=dict(style="carto-positron", zoom=7.2, center=dict(lat=41.3, lon=28.83)))
    return fig


st.title("DryHorizon")
st.write("İstanbul barajları 2040'a kadar hangi koşullarda kritik seviyeye iner?")

presets = default_scenarios(monthly())
with st.sidebar:
    st.header(OWN)
    growth = st.slider("Yıllık tüketim artışı (%)", -1.0, 3.0,
                       round(recent_growth(monthly()) * 100, 1), 0.1)
    rain = st.slider("2040'ta yağış değişimi (%)", -40, 20, 0, 5)
    pet = st.slider("2040'ta buharlaşma değişimi (%)", 0, 20, 0, 1)
    cut = st.slider("2035'e kadar tasarruf ve kayıp azaltma (%)", 0, 40, 10, 5)
    source = st.slider("Yeni su kaynağı (milyon m³/yıl)", 0, 400, 100, 25,
                       help="Karşılaştırma için: Melen ve Yeşilçay'dan 2023'te 749 milyon m³ alındı.")
    source_year = st.slider("Yeni kaynağın başlama yılı", 2028, 2040, 2030, 1,
                            disabled=source == 0)
scenarios = {**presets, OWN: Scenario(growth / 100, rain / 100, pet / 100, cut / 100,
                                      source, source_year)}

compare, map_tab = st.tabs(["Senaryoları karşılaştır", "Baraj haritası"])

with compare:
    names = st.multiselect("Karşılaştırılacak senaryolar (en çok 4)", list(scenarios),
                           default=["Mevcut gidiş", "Kuraklaşma", "Tasarruf", OWN],
                           max_selections=4)
    if not names:
        st.info("Karşılaştırmak için en az bir senaryo seç.")
    else:
        results = {n: simulate(scenarios[n]) for n in names}
        st.subheader("Barajların yıl içinde %20'nin altına inme olasılığı")
        st.plotly_chart(risk_chart(names, results), width="stretch", key="risk")
        st.dataframe(pd.DataFrame([{
            "Senaryo": n,
            "2030 riski": pct(results[n][2][2030]),
            "2035 riski": pct(results[n][2][2035]),
            "2040 riski": pct(results[n][2][2040]),
            "2040 su açığı (milyon m³)": f"{results[n][3]:.0f}",
            "Tüketim artışı": f"%{scenarios[n].demand_growth * 100:.1f}/yıl",
            "Yağış (2040)": f"%{abs(scenarios[n].rain_change) * 100:.0f} {'az' if scenarios[n].rain_change < 0 else 'fazla'}" if scenarios[n].rain_change else "aynı",
            "Tasarruf (2035)": pct(scenarios[n].demand_cut) if scenarios[n].demand_cut else "yok",
            "Yeni kaynak": (f"{scenarios[n].new_source:.0f} milyon m³/yıl, {scenarios[n].source_year}"
                            if scenarios[n].new_source else "yok"),
        } for n in names]), hide_index=True, width="stretch")

        st.subheader("Doluluk aralığı")
        chosen = st.selectbox("Senaryo", names, index=len(names) - 1)
        st.plotly_chart(band_chart(chosen, results[chosen]), width="stretch", key="band")

with map_tab:
    st.subheader("Barajların doluluğu, 26 Aralık 2026")
    t = dam_table()
    st.plotly_chart(dam_map(t), width="stretch", key="map")
    st.dataframe(t.drop(columns=["id", "lon", "lat"]).sort_values("Su (milyon m³)", ascending=False),
                 hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.1f")
                                for c in ("Doluluk (%)", "Kapasite (milyon m³)", "Su (milyon m³)")})
    st.caption("Harita son ölçümü gösterir, kendiliğinden güncellenmez. Senaryolar barajları tek "
               "tek değil toplam olarak hesaplar. Istrancalar beş küçük göletten oluşur. "
               "Su miktarı ve kapasite, İSKİ'nin yayımladığı paylardan yuvarlamalı hesaplanır. "
               "Kaynak: İSKİ, İBB Açık Veri.")

st.caption("Bu bir tahmin değil, senaryo aracıdır. Model kurak yıllarda barajları olduğundan boş "
           "gösterebiliyor; olasılıkları mutlak değil, karşılaştırmalı okuyun. Hazır senaryolardaki "
           "oranlar ve yeni kaynak miktarı resmî plan değil, varsayımdır.")
