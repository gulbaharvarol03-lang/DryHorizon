"""README grafikleri."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

from .data import ROOT, TOTAL_CAPACITY, external, load_monthly
from .model import HOLDOUT, REFIT, TEST, TRAIN, evaluate, fit, load
from .scenarios import RISK_FILE

INK, MUTED = "#191919", "#666666"
BLUE, ORANGE = "#257de0", "#f47230"
plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10, "text.color": INK,
    "axes.edgecolor": "#d0d0d0", "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#ececec",
    "ytick.left": False, "axes.axisbelow": True})


def backtest(df, p, path):
    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    for span, q in ((TRAIN, p), (TEST, p), (HOLDOUT, fit(df, REFIT))):
        _, sim, obs = evaluate(q, df, span)
        t = pd.date_range(span[0], periods=len(sim), freq="MS")
        ax.plot(t, obs / TOTAL_CAPACITY, color=BLUE, lw=2, label="Gözlem")
        ax.plot(t, sim / TOTAL_CAPACITY, color=ORANGE, lw=2, ls=(0, (4, 1.5)), label="Model")
    # Aylık gözlemin olmadığı 2024-2025'te yayımlanan iki tekil değer.
    for day in ("2024-12-26", "2025-12-26"):
        ax.plot(pd.Timestamp(day), external()["occupancy"][day] / 100, "o", color=BLUE,
                ms=8, mec="white", mew=1.5, zorder=3)
    ax.axvline(pd.Timestamp(TEST[0]), color=MUTED, lw=1)
    ax.axvline(pd.Timestamp("2024-01-15"), color=MUTED, lw=1)
    ax.text(pd.Timestamp("2024-03-01"), 1.04, "son sınama", color=MUTED)
    ax.text(pd.Timestamp("2018-11-01"), 1.04, "eğitim", ha="right", color=MUTED)
    ax.text(pd.Timestamp("2019-03-01"), 1.04, "sınama (görülmemiş yıllar)", color=MUTED)
    ax.set_ylim(0, 1.1)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title("Model iniş çıkışları izliyor, 2022-2023'te barajları olduğundan boş gösteriyor",
                 loc="left", weight="bold")
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[:2], l[:2], frameon=False, loc="lower left", ncols=2)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def risk(path):
    table = pd.read_csv(RISK_FILE, index_col="year")
    # Renk iklimi, çizgi türü tasarrufu gösterir.
    style = {"Mevcut gidiş": (BLUE, "-"), "Kuraklaşma": (ORANGE, "-"),
             "Tasarruf": (BLUE, "--"), "Kuraklaşma + tasarruf": (ORANGE, "--"), "Yeni kaynak": ("#6a4ce2", ":")}
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    for name, (c, ls) in style.items():
        ax.plot(table.index, table[name], color=c, ls=ls, lw=2, label=name)
        ax.annotate(f"{name}  %{table[name].iloc[-1] * 100:.0f}",
                    (table.index[-1], table[name].iloc[-1]), xytext=(6, -6 if name == "Yeni kaynak" else 6 if name == "Kuraklaşma + tasarruf" else 0),
                    textcoords="offset points", va="center", color=INK)
    ax.set_ylim(0, 1.05)
    ax.set_xlim(2027, 2040)
    ax.set_xticks([2027, 2030, 2035, 2040])
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title("Barajların yıl içinde %20'nin altına inme olasılığı (simülasyon)",
                 loc="left", weight="bold")
    ax.legend(frameon=False, loc="upper left", ncols=2)
    fig.savefig(path, dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)
    backtest(load_monthly(), load(), out / "backtest.png")
    risk(out / "risk.png")
