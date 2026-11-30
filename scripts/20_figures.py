"""Figures for the paper, from the results tables (run steps 10-17 first).

    python scripts/20_figures.py   -> paper/figures/fig1_layout.png ... fig8_moray.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C, geometry as G  # noqa: E402

R, OUT = C.RESULTS, C.FIGURES
H, M = C.HORNSEA, C.MORAY
BLUE, ORANGE, AQUA, VIOLET, GREY = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#8c8c8c"
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False, "lines.linewidth": 2, "figure.dpi": 150, "savefig.dpi": 200})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / name)


def zero(ax):
    ax.axhline(0, color=MUTED, lw=0.8, zorder=1)


def fig1_layout():
    lay = G.layout()
    ex = pd.read_csv(R / "exposure_by_direction.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1, 1.25]})
    for s, col in zip(["west", "centre", "east"], [BLUE, ORANGE, AQUA]):
        d = lay[(lay.farm == "hornsea1") & (lay.sub_array == s)]
        a.scatter(d.x_m / 1e3, d.y_m / 1e3, s=9, color=col, label=f"Hornsea 1 {s}", lw=0)
    d = lay[lay.farm == "hornsea2"]
    a.scatter(d.x_m / 1e3, d.y_m / 1e3, s=9, color=GREY, label="Hornsea 2", lw=0)
    a.set_aspect("equal")
    a.set_xlabel("km east")
    a.set_ylabel("km north")
    a.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, markerscale=1.5)
    a.set_title("As-built layout (digitised)", loc="left", fontsize=10)
    w = ex.pivot(index="dir_from", columns="sub_array", values="exposure")
    w = w / w.farm.max()
    for s, col in zip(["west", "centre", "east"], [BLUE, ORANGE, AQUA]):
        b.plot(w.index, w[s], color=col, lw=1.5, label=s)
    b.plot(w.index, w.farm, color=TEXT, lw=2, label="farm")
    for s in H["upwind"]:
        b.axvspan(s - 15, s + 15, color=BLUE, alpha=0.06, lw=0)
    b.set_xlim(0, 355)
    b.set_xticks(range(0, 361, 45))
    b.set_xlabel("wind direction, degrees from")
    b.set_ylabel("exposure index (farm maximum = 1)")
    b.set_title("Exposure of Hornsea 1 to Hornsea 2 (shaded: 225-315)", loc="left", fontsize=10)
    b.legend(fontsize=8)
    save(fig, "fig1_layout.png")


def fig2_monthly():
    m = pd.read_csv(R / "monthly_gap.csv", index_col=0)
    m.index = pd.PeriodIndex(m.index, freq="M").to_timestamp()
    fig, ax = plt.subplots(figsize=(10, 4))
    zero(ax)
    ax.axvspan(pd.Timestamp(H["ramp"][0]), pd.Timestamp(H["ramp"][1]), color=GREY, alpha=0.15, lw=0,
               label="Hornsea 2 commissioning")
    for col, c, lab in [("controls_gap_pp", ORANGE, "five control farms (pooled)"),
                        ("hornsea1_gap_pp", BLUE, "Hornsea 1")]:
        ax.plot(m.index, m[col], color=c, lw=0.8, alpha=0.45)
        ax.plot(m.index, m[col].rolling(6, center=True, min_periods=3).mean(), color=c, lw=2, label=f"{lab}, 6-month mean")
    ax.set_ylabel("actual/expected, 240-300 minus other sectors (pp)")
    ax.set_title("Sector gap by month, 5-11 m/s", loc="left", fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    save(fig, "fig2_monthly_gap.png")


def fig3_event_study():
    e = pd.read_csv(R / "event_study_halfyear.csv")
    fig, ax = plt.subplots(figsize=(10, 4))
    zero(ax)
    hy = sorted(e.half_year.unique())
    x = {h: i for i, h in enumerate(hy)}
    for (mod, d), col, off in zip(e.groupby("model", sort=False), [GREY, BLUE], [-0.12, 0.12]):
        xs = d.half_year.map(x) + off
        ax.errorbar(xs, d.coef_pp, yerr=[d.coef_pp - d.ci95_lo, d.ci95_hi - d.coef_pp], fmt="o", ms=5,
                    color=col, ecolor=col, elinewidth=1.2, capsize=0, label=mod)
    k = sum(1 for h in hy if h < "2022")
    ax.axvline(k - 0.5, color=MUTED, lw=0.8, ls=":")
    ax.set_xticks(range(len(hy)))
    ax.set_xticklabels(hy, rotation=45, ha="right")
    ax.set_ylabel("change of sector gap vs pre window (pp)")
    ax.set_title("Half-year event study (95 % CI, 2-week block bootstrap)", loc="left", fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    save(fig, "fig3_event_study.png")


def fig4_directional():
    d = pd.read_csv(R / "directional_change.csv", index_col=0)
    m = pd.read_csv(R / "wakemodel_directional.csv").query("part == 'farm'")
    fig, ax = plt.subplots(figsize=(10, 4))
    zero(ax)
    obs = d.hornsea1_minus_controls - d.hornsea1_minus_controls.median()     # shape only: the estimator uses differences
    ax.plot(obs.index, obs, color=TEXT, lw=0.8, alpha=0.4)
    ax.plot(obs.index, G.smooth3(obs.values), color=TEXT, lw=2, label="measured: Hornsea 1 minus controls, relative to its median (3-bin mean)")
    for mod, col, name in [("turbopark", BLUE, "TurbOPark"), ("bastankhah", ORANGE, "Bastankhah")]:
        t = m[m.model == mod]
        ax.plot(t.dir_from, 100 * (t.ratio_climate_weighted - 1), color=col, lw=1.8, label=f"model: {name}")
    ax.set_xlim(0, 355)
    ax.set_xticks(range(0, 361, 30))
    ax.set_xlabel("wind direction, degrees from")
    ax.set_ylabel("change of actual/expected (pp)")
    ax.set_title("Where the loss sits: measured post-minus-pre change vs wake models, 5-11 m/s", loc="left", fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    save(fig, "fig4_directional.png")


def fig5_windspeed():
    b = pd.read_csv(R / "by_windspeed.csv")
    fig, ax = plt.subplots(figsize=(6, 3.6))
    zero(ax)
    ax.bar(range(len(b)), b.gap_pp, color=BLUE, width=0.6)
    ax.set_xticks(range(len(b)))
    ax.set_xticklabels([s.strip("(]").replace(", ", "-") for s in b.band])
    ax.set_xlabel("wind speed at 100 m (m/s)")
    ax.set_ylabel("sector gap after Hornsea 2 (pp)")
    ax.set_title("Hornsea 1 sector gap by wind speed, after Hornsea 2", loc="left", fontsize=10)
    save(fig, "fig5_windspeed.png")


def fig6_units():
    u = pd.read_csv(R / "units_vs_farm.csv").query("controls == 'five controls'")
    lab = {"T_HOWAO-1": "west (T_HOWAO-1)", "T_HOWAO-2": "centre (T_HOWAO-2)", "T_HOWAO-3": "east (T_HOWAO-3)"}
    u = u.assign(name=u.series.map(lab).fillna(u.series))
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    ax.axvline(0, color=MUTED, lw=0.8, zorder=1)
    y = np.arange(len(u))[::-1]
    ax.errorbar(u.change_pp, y, xerr=[u.change_pp - u.ci95_lo, u.ci95_hi - u.change_pp], fmt="o", ms=6, color=BLUE,
                elinewidth=1.4)
    ax.set_yticks(y)
    ax.set_yticklabels(u.name)
    ax.set_xlabel("change of own actual/expected, triple difference (pp)")
    ax.set_title("Hornsea 1 by unit: the west takes most of the loss", loc="left", fontsize=10)
    ax.grid(axis="y", visible=False)
    save(fig, "fig6_units.png")


def fig7_cerra():
    c = pd.read_csv(R / "cerra_main.csv")
    winds = list(dict.fromkeys(c.wind))
    ctrls = list(dict.fromkeys(c.controls))
    fig, ax = plt.subplots(figsize=(8, 3.8))
    zero(ax)
    cols = [BLUE, ORANGE, AQUA, VIOLET]
    for k, (w, col) in enumerate(zip(winds, cols)):
        d = c[c.wind == w].set_index("controls").reindex(ctrls)
        x = np.arange(len(ctrls)) + (k - 1.5) * 0.17
        ax.errorbar(x, d.estimate_pp, yerr=[d.estimate_pp - d.ci95_lo, d.ci95_hi - d.estimate_pp], fmt="o", ms=5,
                    color=col, elinewidth=1.2, label=w)
    ax.set_xticks(range(len(ctrls)))
    ax.set_xticklabels(ctrls)
    ax.set_ylabel("change of sector gap (pp)")
    ax.set_title("Main estimate on the 3-hourly CERRA hours, four wind inputs", loc="left", fontsize=10)
    ax.legend(fontsize=8, ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.32))
    save(fig, "fig7_cerra.png")


def fig8_moray():
    m = pd.read_csv(R / "moray_monthly_gap.csv", parse_dates=["month"]).set_index("month")
    b = pd.read_csv(R / "moray_dose_bins.csv", index_col=0)
    fig, (a, c) = plt.subplots(1, 2, figsize=(10, 3.8), gridspec_kw={"width_ratios": [1.7, 1]})
    zero(a)
    a.axvspan(pd.Timestamp(M["ramp"][0]), pd.Timestamp(M["ramp"][1]), color=GREY, alpha=0.15, lw=0,
              label="Moray West commissioning")
    g = 100 * m.gap
    a.plot(g.index, g, color=BLUE, lw=0.8, alpha=0.45)
    a.plot(g.index, g.rolling(6, center=True, min_periods=3).mean(), color=BLUE, lw=2, label="Moray East, 6-month mean")
    a.set_ylim(-60, 60)
    a.set_ylabel("actual/expected, 210-270 minus other (pp)")
    a.set_title("Moray East sector gap by month", loc="left", fontsize=10)
    a.legend(fontsize=8, loc="lower left")
    zero(c)
    bb = b.drop("pre (no Moray West)")
    c.plot([0], [b.loc["pre (no Moray West)", "gap_pp"]], "s", color=GREY, ms=7, label="before Moray West")
    c.plot(bb.dose_mean_up, bb.gap_pp, "o-", color=BLUE, ms=6, label="Moray West period, by dose bin")
    c.set_xlabel("Moray West output / its potential")
    c.set_ylabel("sector gap (pp)")
    c.set_title("Gap vs how much of Moray West runs", loc="left", fontsize=10)
    c.legend(fontsize=8, loc="lower left")
    save(fig, "fig8_moray.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for f in [fig1_layout, fig2_monthly, fig3_event_study, fig4_directional, fig5_windspeed, fig6_units, fig7_cerra,
              fig8_moray]:
        f()
