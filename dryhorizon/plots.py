"""README grafikleri."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

from .data import ROOT, TOTAL_CAPACITY, load_monthly
from .model import TEST, TRAIN, evaluate, load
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
    for span in (TRAIN, TEST):
        _, sim, obs = evaluate(p, df, span)
        t = pd.date_range(span[0], periods=len(sim), freq="MS")
        ax.plot(t, obs / TOTAL_CAPACITY, color=BLUE, lw=2, label="Gözlem")
        ax.plot(t, sim / TOTAL_CAPACITY, color=ORANGE, lw=2, ls=(0, (4, 1.5)), label="Model")
    ax.axvline(pd.Timestamp(TEST[0]), color=MUTED, lw=1)
    ax.text(pd.Timestamp("2018-11-01"), 1.04, "eğitim", ha="right", color=MUTED)
    ax.text(pd.Timestamp("2019-03-01"), 1.04, "sınama (model bu yılları görmedi)", color=MUTED)
    ax.set_ylim(0, 1.1)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title("2018'e kadar iyi izliyor, sonra barajları olduğundan boş gösteriyor",
                 loc="left", weight="bold")
    h, l = ax.get_legend_handles_labels()
    ax.legend(h[:2], l[:2], frameon=False, loc="lower left", ncols=2)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def risk(path):
    table = pd.read_csv(RISK_FILE, index_col="year")
    # Renk iklimi, çizgi türü tasarrufu gösterir.
    style = {"Mevcut gidiş": (BLUE, "-"), "Kuraklaşma": (ORANGE, "-"),
             "Tasarruf": (BLUE, "--"), "Kuraklaşma + tasarruf": (ORANGE, "--")}
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    for name, (c, ls) in style.items():
        ax.plot(table.index, table[name], color=c, ls=ls, lw=2, label=name)
        ax.annotate(f"{name}  %{table[name].iloc[-1] * 100:.0f}",
                    (table.index[-1], table[name].iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", color=INK)
    ax.set_ylim(0, 1.05)
    ax.set_xlim(2024, 2040)
    ax.set_xticks(range(2024, 2041, 4))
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
