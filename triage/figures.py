"""Publication figures for the paper, the report and the decks, drawn from the result tables.

Run (after triage.analysis):  python -m triage.figures   -> docs/figures/*.png (300 dpi)
"""
from __future__ import annotations

import re
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from . import data
from .analysis import OUT

FIG = data.ROOT / "docs" / "figures"
BLUE, GREY, TEAL, RED, AMBER = "#3d5af1", "#9aa3b2", "#1f9d8a", "#c5302a", "#e08a1e"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 10, "axes.titleweight": "bold", "savefig.dpi": 300, "savefig.bbox": "tight"})


def ci(text: str) -> list[float]:
    """'0.838 (0.816 to 0.862)' -> [0.838, 0.816, 0.862]."""
    return [float(v) for v in re.findall(r"-?\d+\.?\d*", str(text))]


def save(fig, name: str) -> None:
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


def study_design() -> None:
    cohort = pd.read_csv(OUT / "cohort_by_year.csv")
    dev, test = cohort[cohort.YEAR < data.TEST_YEAR], cohort[cohort.YEAR == data.TEST_YEAR]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")

    def box(x, y, w, h, text, colour):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.12", fc=colour, ec="#55607a", lw=0.8))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color="#55607a", lw=0.9))

    box(3.0, 4.9, 4.0, 0.9, f"NHAMCS emergency visits 2015-2022\n{cohort.visits.sum():,} visits", "#eef0ff")
    box(0.4, 3.2, 4.2, 1.0, f"Development: 2015-2021\n{dev.visits.sum():,} visits ({dev.labelled.sum():,} with a triage level)", "#f1f3f6")
    box(5.4, 3.2, 4.2, 1.0, f"Test: 2022, used once\n{test.visits.sum():,} visits ({test.labelled.sum():,} with a triage level)", "#fdf0e0")
    box(0.4, 1.5, 4.2, 1.0, "Task 1: reproduce the nurse's level\nvisits with a triage level", "#ffffff")
    box(5.4, 1.5, 4.2, 1.0, "Task 2: critical outcome and admission\nall visits", "#ffffff")
    box(1.6, 0.1, 6.8, 0.8, "Tuning with whole hospitals held out  |  intervals resample hospitals", "#f1f3f6")
    arrow(4.2, 4.9, 2.5, 4.2); arrow(5.8, 4.9, 7.5, 4.2)
    for x in (2.5, 7.5):
        arrow(x, 3.2, x, 2.5); arrow(x, 1.5, x, 0.9)
    save(fig, "fig_study_design")


def outcome_ranking() -> None:
    auc = pd.read_csv(OUT / "outcome_auc.csv")
    auc = auc[auc.visits != "all 2022 visits"]
    scores = [("nurse triage level", "Nurse's triage level", GREY), ("triage model, predicted level (5 values)", "Model copying the nurse", GREY),
              ("outcome model", "Outcome model", BLUE), ("outcome model + nurse level", "Outcome model + nurse's level", BLUE)]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
    for ax, (outcome, title) in zip(axes, [("critical", "Critical outcome"), ("admitted", "Hospital admission")]):
        for i, (key, label, colour) in enumerate(scores):
            e, lo, hi = ci(auc[(auc.outcome == outcome) & (auc.score == key)].AUC.iloc[0])
            ax.barh(i, e - 0.5, left=0.5, color=colour, height=0.62)
            ax.errorbar(e, i, xerr=[[e - lo], [hi - e]], color="#1a2033", capsize=3, lw=1)
            ax.text(hi + 0.008, i, f"{e:.3f}", va="center", fontsize=8)
        ax.set_yticks(range(len(scores)), [s[1] for s in scores]); ax.invert_yaxis()
        ax.set_xlim(0.5, 0.95); ax.set_xlabel("AUC (0.5 = chance)"); ax.set_title(title)
    save(fig, "fig_outcome_ranking")


def alert() -> None:
    alerts, by_age = pd.read_csv(OUT / "second_look_alert.csv"), pd.read_csv(OUT / "second_look_alert_by_age.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
    x = [ci(v)[0] for v in alerts["alerts per 100 Level 3-5 patients"]]
    caught = [ci(v) for v in alerts["critical patients caught"]]
    axes[0].errorbar(x, [100 * c[0] for c in caught], yerr=[[100 * (c[0] - c[1]) for c in caught], [100 * (c[2] - c[0]) for c in caught]],
                     fmt="o-", color=BLUE, capsize=3)
    for xi, c in zip(x, caught):
        axes[0].annotate(f"{100 * c[0]:.0f}%", (xi, 100 * c[0]), textcoords="offset points", xytext=(8, -4), fontsize=8)
    axes[0].set_xlabel("alerts per 100 Level 3-5 patients"); axes[0].set_ylabel("missed critical patients caught (%)")
    axes[0].set_ylim(0, 100); axes[0].set_xlim(0, 30); axes[0].set_title("Alert trade-off")
    width = 0.38
    axes[1].bar([i - width / 2 for i in range(len(by_age))], by_age["alerts per 100 patients"], width, color=AMBER, label="alerts per 100")
    axes[1].bar([i + width / 2 for i in range(len(by_age))], 100 * by_age["critical patients caught"], width, color=BLUE, label="critical caught (%)")
    axes[1].set_xticks(range(len(by_age)), by_age.age); axes[1].set_title("Standard alert, by age"); axes[1].legend(fontsize=7, frameon=False)
    save(fig, "fig_alert")


def temporal() -> None:
    rolling, cohort = pd.read_csv(OUT / "temporal_validation.csv"), pd.read_csv(OUT / "cohort_by_year.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6))
    axes[0].plot(rolling["test year"], rolling["critical AUC"], "o-", color=BLUE, label="critical outcome")
    axes[0].plot(rolling["test year"], rolling["admitted AUC"], "o-", color=TEAL, label="hospital admission")
    axes[0].set_ylim(0.7, 0.9); axes[0].set_xticks(rolling["test year"]); axes[0].set_ylabel("AUC")
    axes[0].set_title("Trained on earlier years, tested on each year"); axes[0].legend(fontsize=7, frameon=False)
    axes[1].plot(cohort.YEAR, cohort["critical_% (all visits)"], "o-", color=RED, label="critical outcome")
    axes[1].plot(cohort.YEAR, cohort["admitted_% (all visits)"], "o-", color=TEAL, label="hospital admission")
    axes[1].set_ylim(0, 18); axes[1].set_ylabel("% of visits"); axes[1].set_title("Outcome rates by year"); axes[1].legend(fontsize=7, frameon=False)
    save(fig, "fig_temporal")


def region() -> None:
    regions = pd.read_csv(OUT / "region_validation.csv")
    fig, ax = plt.subplots(figsize=(4.6, 2.6))
    width = 0.38
    for offset, column, colour, label in [(-width / 2, "critical AUC", BLUE, "region held out of training"),
                                          (width / 2, "critical AUC, model trained on all regions", GREY, "trained on all regions")]:
        ax.bar([i + offset for i in range(len(regions))], regions[column], width, color=colour, label=label)
    ax.set_xticks(range(len(regions)), regions["held-out region"]); ax.set_ylim(0.5, 0.95); ax.set_ylabel("critical-outcome AUC, 2022")
    ax.set_title("Geographic validation"); ax.legend(fontsize=7, frameon=False, loc="lower right")
    save(fig, "fig_region")


def ablation() -> None:
    table = pd.read_csv(OUT / "ablation.csv")
    full = table.weighted_kappa.iloc[0]
    rest = table.iloc[1:].assign(loss=lambda d: full - d.weighted_kappa).sort_values("loss")
    fig, ax = plt.subplots(figsize=(4.8, 2.8))
    ax.barh(rest.setting.str.replace("without ", ""), rest.loss, color=BLUE)
    ax.set_xlabel("weighted kappa lost when the inputs are removed"); ax.set_title("Which inputs matter for the triage level")
    save(fig, "fig_ablation")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for draw in (study_design, outcome_ranking, alert, temporal, region, ablation):
        draw()
    for name in ["confusion_matrix", "calibration", "outcome_calibration", "decision_curve", "attribution", "cost_tradeoff", "shap_summary"]:
        shutil.copyfile(OUT / f"{name}.png", FIG / f"fig_{name}.png")           # drawn by triage.analysis
    print(f"{len(list(FIG.glob('*.png')))} figures -> {FIG}")


if __name__ == "__main__":
    main()
