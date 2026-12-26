"""DryHorizon paneli: streamlit run app.py"""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from dryhorizon.data import TOTAL_CAPACITY, load_monthly
from dryhorizon.scenarios import CRITICAL, Scenario, load_fits, recent_growth, run, yearly_risk

st.set_page_config(page_title="DryHorizon", layout="wide")
st.title("DryHorizon")
st.write("İstanbul barajları 2040'a kadar hangi koşullarda kritik seviyeye iner?")


@st.cache_data
def monthly():
    return load_monthly()


@st.cache_data(max_entries=30)
def simulate(growth, rain, pet, cut):
    m, v, u = run(monthly(), load_fits(), Scenario(growth, rain, pet, cut), n=1000)
    q = np.quantile(v[:, 1:] / TOTAL_CAPACITY, [0.05, 0.5, 0.95], axis=0)
    return m, q, yearly_risk(m, v), float(u[:, -12:].sum(axis=1).mean())


with st.sidebar:
    st.header("Senaryo")
    growth = st.slider("Yıllık tüketim artışı (%)", -1.0, 3.0,
                       round(recent_growth(monthly()) * 100, 1), 0.1)
    rain = st.slider("2040'ta yağış değişimi (%)", -40, 20, 0, 5)
    pet = st.slider("2040'ta buharlaşma değişimi (%)", 0, 20, 0, 1)
    cut = st.slider("2035'e kadar tasarruf ve kayıp azaltma (%)", 0, 40, 0, 5)

months, q, risk, unmet = simulate(growth / 100, rain / 100, pet / 100, cut / 100)
a, b, c = st.columns(3)
a.metric("2030'da kritik seviye olasılığı", f"%{risk[2030] * 100:.0f}")
b.metric("2040'ta kritik seviye olasılığı", f"%{risk[2040] * 100:.0f}")
c.metric("2040'ta karşılanamayan su", f"{unmet:.0f} milyon m³")

fig = go.Figure()
fig.add_scatter(x=months, y=q[2], line_width=0, showlegend=False, hoverinfo="skip")
fig.add_scatter(x=months, y=q[0], line_width=0, fill="tonexty",
                fillcolor="rgba(37,125,224,.18)", name="%90 aralık", hoverinfo="skip")
fig.add_scatter(x=months, y=q[1], line=dict(color="#257de0", width=2), name="Ortanca")
fig.add_hline(y=CRITICAL, line=dict(color="#dc3c3d", width=1),
              annotation_text="Kritik seviye (%20)")
fig.update_layout(title="Ay sonu toplam doluluk", hovermode="x unified", height=420,
                  yaxis=dict(tickformat=".0%", range=[0, 1.02]))
st.plotly_chart(fig, width="stretch")

with st.expander("Yıllık risk tablosu"):
    st.dataframe(risk.rename("Olasılık").rename_axis("Yıl").to_frame().style.format("{:.0%}"))
st.caption("Bu bir tahmin değil, senaryo aracıdır. Model 2019-2023 sınamasında barajları "
           "olduğundan boş gösterdi; olasılıkları mutlak değil, karşılaştırmalı okuyun. "
           "Yeni su kaynağı yapılmadığı varsayılır.")
