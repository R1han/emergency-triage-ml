"""Validation of the selected model (run after triage.train).

  1 Cohort        who is in the data, and how visits without a triage level differ
  2 Performance   2022 test metrics for every model, 95% CIs from a hospital-cluster bootstrap
  3 Calibration   do the predicted probabilities match observed frequencies in 2022?
  4 Outcomes      outcome models vs the nurse's level: ranking, calibration, decision curve, second-look alert
  5 Fairness      errors by age, sex, race/ethnicity and payer (payer and race are never inputs)
  6 Robustness    feature-group ablation, random vs hospital folds, pooling years, year-by-year validation,
                  feature attribution, conformal sets

Run (after triage.train and triage.outcomes):  python -m triage.analysis    -> outputs/analysis/*.csv, *.png, report.md
"""
from __future__ import annotations

import json
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import xgboost
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from . import data, features as ft, modeling as md, train

OUT = train.OUT / "analysis"
LEVEL_VALUES = np.arange(1, md.K + 1)
HEADLINE = ["macro_f1", "weighted_kappa", "undertriage", "overtriage", "recall_L1", "high_acuity_sensitivity"]


def table(df: pd.DataFrame) -> str:
    """DataFrame -> markdown table."""
    fmt = lambda v: f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v)
    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    return "\n".join(rows + ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False)])


def with_ci(est, lo, hi, signed: bool = False) -> str:
    f = "+.3f" if signed else ".3f"
    return f"{est:{f}} ({lo:{f}} to {hi:{f}})"


def main() -> None:
    warnings.filterwarnings("ignore")
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    sel = json.loads((train.OUT / "selection.json").read_text())
    name, uw, params = sel["selected_model"], sel["under_weight"], sel["best_params"][sel["selected_model"]]
    saved = np.load(train.OUT / "probabilities.npz")
    # all visits (outcome task); the visits with a triage level, in the same order, are the triage task
    allv, X_all, level_all, hosp_all, dev_all = train.load(labelled_only=False)
    has = level_all >= 0
    lab, X, y0, hospitals, dev = allv[has].reset_index(drop=True), X_all[has].reset_index(drop=True), level_all[has], hosp_all[has], dev_all[has]
    X_dev, y_dev, X_te, y_te, h_te = X[dev], y0[dev], X[~dev], y0[~dev], hospitals[~dev]
    lab_te = lab[~dev].reset_index(drop=True)
    oof, p_te = saved[f"oof__{name}"], saved[f"test__{name}"]
    decide = lambda p: md.cost_sensitive_predict(p, uw)
    rule = f"cost-sensitive (under-triage x{uw:g})"
    outcome = ft.outcomes(lab)
    fit_predict = lambda Xa, ya, Xb, **kw: md.build(name, params, **kw).fit(Xa, ya).predict_proba(Xb)
    lines = ["# Analysis report", "",
             f"Selected model: **{name}** {json.dumps(params)}. Development set 2015-2021 ({dev.sum():,} visits), "
             f"test set 2022 ({(~dev).sum():,} visits, {len(np.unique(h_te))} hospitals). "
             "All confidence intervals resample whole hospitals (1,000 replicates).", ""]

    # ================= 1 cohort
    print("1 cohort ...")
    pooled = data.load_pooled()
    code = pd.to_numeric(pooled[ft.TARGET]).astype(int)
    pooled_out = ft.outcomes(pooled)
    by_year = pd.DataFrame({"visits": pooled.groupby("YEAR").size(), "labelled": lab.groupby("YEAR").size()})
    by_year["labelled_%"] = 100 * by_year.labelled / by_year.visits
    levels = pd.crosstab(lab.YEAR, lab[ft.TARGET].astype(int), normalize="index") * 100
    by_year = by_year.join(levels.rename(columns=lambda l: f"L{l}_%"))
    by_year = by_year.join((100 * pooled_out.groupby(pooled.YEAR).mean()).rename(columns=lambda o: f"{o}_% (all visits)")).round(1).reset_index()
    by_year.to_csv(OUT / "cohort_by_year.csv", index=False)
    status = code.map(lambda c: "triage level recorded" if c in ft.LEVELS else
                      {-8: "unknown (-8)", 7: "hospital does not triage (7)", 0: "no triage (0)", -9: "blank (-9)"}[c])
    excluded = pd.DataFrame({
        "visits": status.value_counts(),
        "mean_age": pd.to_numeric(pooled.AGE).groupby(status).mean(),
        "ambulance_%": 100 * (pd.to_numeric(pooled.ARREMS) == 1).groupby(status).mean(),
        "admitted_%": 100 * pooled_out.admitted.groupby(status).mean(),
        "critical_%": 100 * pooled_out.critical.groupby(status).mean(),
    }).round(1).rename_axis("triage level field").reset_index()
    excluded.to_csv(OUT / "cohort_excluded.csv", index=False)
    lines += ["## 1 Cohort", "", table(by_year), "",
              "Visits without a usable triage level are excluded. How they differ (all years):", "", table(excluded), ""]

    # ================= 2 performance on the 2022 test set
    print("2 performance ...")
    headline = lambda y, p: [md.decision_metrics(y, p)[k] for k in HEADLINE]
    rank = lambda y, x: [roc_auc_score(y, x), average_precision_score(y, x)]
    rows, preds = [], {m: saved[f"test__{m}"].argmax(1) for m in [*md.MODELS, md.STACK]}
    preds = {**{f"{m}, most likely level": p for m, p in preds.items()}, f"{name}, {rule}": decide(p_te)}
    for label, p in preds.items():
        est, lo, hi = md.cluster_bootstrap(headline, h_te, y_te, p)
        rows.append({"model and decision": label, **{k: with_ci(*v) for k, v in zip(HEADLINE, zip(est, lo, hi))}})
    perf = pd.DataFrame(rows); perf.to_csv(OUT / "test_metrics_with_ci.csv", index=False)
    base = preds[f"{name}, most likely level"]
    est, lo, hi = md.cluster_bootstrap(lambda y, a, b: np.subtract(headline(y, b), headline(y, a)), h_te, y_te, base, decide(p_te))
    change = pd.DataFrame([{"metric": k, "change with the cost-sensitive rule": with_ci(e, l, h, True)}
                           for k, e, l, h in zip(HEADLINE, est, lo, hi)])
    national = pd.DataFrame([{"decision": d, **{k: md.decision_metrics(y_te, p, lab_te.PATWT)[k] for k in HEADLINE}}
                             for d, p in [("most likely level", base), (rule, decide(p_te))]])
    national.to_csv(OUT / "test_metrics_survey_weighted.csv", index=False)
    # Ranking, separate from where the level cut-offs fall: can the model's probabilities pick out the urgent patients?
    acuity = []
    for label, truth, score in [("Level 1 vs the rest", y_te == 0, p_te[:, 0]), ("Level 1-2 vs the rest", y_te <= 1, p_te[:, :2].sum(1))]:
        e, lo, hi = md.cluster_bootstrap(rank, h_te, truth, score)
        acuity.append({"task": label, "patients": int(truth.sum()), "AUC": with_ci(e[0], lo[0], hi[0]), "average precision": with_ci(e[1], lo[1], hi[1])})
    acuity = pd.DataFrame(acuity); acuity.to_csv(OUT / "high_acuity_ranking.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))
    for ax, (label, p) in zip(axes, [("most likely level", base), (rule, decide(p_te))]):
        cm = confusion_matrix(y_te, p, labels=list(range(md.K)))
        norm = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
        for i in range(md.K):
            for j in range(md.K):
                colour = "white" if norm[i, j] > 0.55 else ("#b23a1e" if j > i else "#1b2a32")
                ax.text(j, i, f"{cm[i, j]}\n{norm[i, j]:.0%}", ha="center", va="center", fontsize=8, color=colour)
        ticks = [f"{l}\n{ft.LEVEL_NAMES[l]}" for l in ft.LEVELS]
        ax.set_xticks(range(md.K), ticks, fontsize=7); ax.set_yticks(range(md.K), ticks, fontsize=7)
        ax.set_xlabel("predicted level"); ax.set_ylabel("nurse-assigned level")
        ax.set_title(f"{name}, {label}\n(red text = under-triage)", fontsize=9)
    fig.tight_layout(); fig.savefig(OUT / "confusion_matrix.png", dpi=150); plt.close(fig)

    sweep = pd.read_csv(train.OUT / "cost_weight_sweep.csv")
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for col, colour, label in [("undertriage", "#e4572e", "under-triage"), ("overtriage", "#3a7ca5", "over-triage"),
                               ("high_acuity_sensitivity", "#2a9d8f", "Level 1-2 kept as Level 1-2")]:
        ax.plot(sweep.under_weight, 100 * sweep[col], "o-", color=colour, label=label)
    ax.axhline(100 * train.OVERTRIAGE_LIMIT, ls=":", color="#3a7ca5"); ax.axvline(uw, ls="--", color="grey")
    ax.set_xlabel("cost of under-triage relative to over-triage"); ax.set_ylabel("% of visits"); ax.legend(fontsize=8)
    ax.set_title("Cost-sensitive decision: trade-off (development set, out-of-fold)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "cost_tradeoff.png", dpi=150); plt.close(fig)

    lines += ["## 2 Performance on the 2022 test set", "",
              "Agreement with the triage nurse. Under-triage = model less urgent than the nurse.", "", table(perf), "",
              f"Effect of the cost-sensitive rule on the same visits (weight {uw:g}, chosen on development data as the "
              f"lowest under-triage with over-triage within {train.OVERTRIAGE_LIMIT:.0%}):", "", table(change), "",
              "How well the model's probabilities rank the nurse's high-acuity patients, whatever level it then assigns:", "", table(acuity), "",
              "Survey-weighted (PATWT) national estimates:", "", table(national), ""]

    # ================= 3 calibration
    print("3 calibration ...")
    calib = pd.DataFrame({"level": [f"{l} {ft.LEVEL_NAMES[l]}" for l in ft.LEVELS],
                          "mean predicted probability": p_te.mean(0), "observed frequency": np.bincount(y_te, minlength=md.K) / len(y_te)})
    calib.to_csv(OUT / "calibration.csv", index=False)
    prob = pd.DataFrame([{"data": d, **md.probability_metrics(y, p)} for d, y, p in
                         [("development (out-of-fold)", y_dev, oof), ("test 2022", y_te, p_te)]])
    fig, axes = plt.subplots(1, md.K, figsize=(13, 2.9), sharey=True)
    for k, ax in enumerate(axes):
        bins = pd.qcut(p_te[:, k], 10, duplicates="drop")
        g = pd.DataFrame({"p": p_te[:, k], "y": y_te == k}).groupby(bins, observed=True).mean()
        ax.plot([0, 1], [0, 1], ls=":", color="grey"); ax.plot(g.p, g.y, "o-", color="#3a7ca5")
        top = max(g.p.max(), g.y.max()) * 1.1
        ax.set_xlim(0, top); ax.set_ylim(0, top); ax.set_title(f"Level {k + 1}", fontsize=9); ax.set_xlabel("predicted")
    axes[0].set_ylabel("observed")
    fig.suptitle("Calibration on the 2022 test set (deciles of predicted probability)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "calibration.png", dpi=150); plt.close(fig)
    lines += ["## 3 Calibration", "", table(prob), "", table(calib), ""]

    # ================= 4 outcomes
    print("4 outcome models ...")
    osaved = np.load(train.OUT / "outcome_probabilities.npz")
    out_all = ft.outcomes(allv)
    te_all = ~dev_all
    in_lab = has[te_all]                       # which 2022 visits have a triage level (same order as y_te)
    nurse_te = y_te + 1.0
    auc_rows, risk, risk_nurse, cal_rows = [], {}, {}, []
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.8))
    for ax, o in zip(axes, ["critical", "admitted"]):
        t_all, r_all = out_all[o].to_numpy()[te_all], osaved[f"test__{o}"]
        t = t_all[in_lab]
        risk[o], risk_nurse[o] = r_all[in_lab], osaved[f"test_with_nurse__{o}"]
        scores = {"nurse triage level": -nurse_te, "triage model, predicted level (5 values)": -(decide(p_te) + 1.0),
                  "triage model, expected level (continuous)": -(p_te @ LEVEL_VALUES),
                  "outcome model without medical history": osaved[f"test_no_history__{o}"][in_lab],
                  "outcome model trained only on visits with a triage level": osaved[f"test_labelled_only__{o}"][in_lab],
                  "outcome model": risk[o], "outcome model + nurse level": risk_nurse[o]}
        for label, s in scores.items():
            a = md.cluster_bootstrap(rank, h_te, t, s)
            d = md.cluster_bootstrap(lambda y, x, ref: roc_auc_score(y, x) - roc_auc_score(y, ref), h_te, t, s, scores["nurse triage level"])
            auc_rows.append({"outcome": o, "visits": "2022 with a triage level", "events": int(t.sum()), "score": label,
                             "AUC": with_ci(a[0][0], a[1][0], a[2][0]), "average precision": with_ci(a[0][1], a[1][1], a[2][1]),
                             "AUC difference vs nurse": "-" if label.startswith("nurse") else with_ci(*d, signed=True)})
        a = md.cluster_bootstrap(rank, hosp_all[te_all], t_all, r_all)
        auc_rows.append({"outcome": o, "visits": "all 2022 visits", "events": int(t_all.sum()), "score": "outcome model",
                         "AUC": with_ci(a[0][0], a[1][0], a[2][0]), "average precision": with_ci(a[0][1], a[1][1], a[2][1]),
                         "AUC difference vs nurse": "-"})
        # calibration of the risk on all 2022 visits
        slope, intercept = md.calibration_slope_intercept(t_all, r_all)
        cal_rows.append({"outcome": o, "visits": int(len(t_all)), "observed rate": float(t_all.mean()), "mean predicted risk": float(r_all.mean()),
                         "observed/expected": float(t_all.mean() / r_all.mean()),
                         "observed/expected before recalibration": float(t_all.mean() / osaved[f"test_as_trained__{o}"].mean()),
                         "calibration slope": slope, "calibration intercept": intercept,
                         "Brier score": float(np.mean((r_all - t_all) ** 2))})
        g = pd.DataFrame({"p": r_all, "y": t_all}).groupby(pd.qcut(r_all, 10, duplicates="drop"), observed=True).mean()
        top = max(g.p.max(), g.y.max()) * 1.1
        ax.plot([0, top], [0, top], ls=":", color="grey"); ax.plot(g.p, g.y, "o-", color="#3a7ca5")
        ax.set_xlabel("predicted risk"); ax.set_ylabel("observed rate")
        ax.set_title(f"{'Critical outcome' if o == 'critical' else 'Hospital admission'} (deciles, all 2022 visits)", fontsize=9)
    fig.tight_layout(); fig.savefig(OUT / "outcome_calibration.png", dpi=150); plt.close(fig)
    auc = pd.DataFrame(auc_rows); auc.to_csv(OUT / "outcome_auc.csv", index=False)
    ocal = pd.DataFrame(cal_rows); ocal.to_csv(OUT / "outcome_calibration.csv", index=False)

    # Decision curve: is acting on the model worth more than acting on the nurse's level? (2022 visits with a level)
    crit = outcome.critical.to_numpy()[~dev] == 1
    strategies = {"flag everyone": lambda th: np.ones(len(crit), bool), "nurse Level 1-2": lambda th: y_te <= 1,
                  "nurse Level 1-3": lambda th: y_te <= 2, "outcome model": lambda th: risk["critical"] >= th,
                  "outcome model + nurse level": lambda th: risk_nurse["critical"] >= th}
    grid = np.arange(0.01, 0.31, 0.01)
    curves = {s: [md.net_benefit(crit, rule(th), th) for th in grid] for s, rule in strategies.items()}
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    for s, values in curves.items():
        ax.plot(100 * grid, 1000 * np.array(values), label=s)
    ax.axhline(0, color="grey", lw=0.8); ax.set_ylim(-5, 1000 * crit.mean() * 1.05)
    ax.set_xlabel("risk of a critical outcome at which acting is justified (%)"); ax.set_ylabel("net benefit per 1,000 patients")
    ax.set_title("Decision curve, critical outcome (2022 test set)", fontsize=10); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "decision_curve.png", dpi=150); plt.close(fig)
    dca = pd.DataFrame([{"act when risk is at least": f"{th:.0%}", **{s: 1000 * md.net_benefit(crit, rule(th), th) for s, rule in strategies.items()}}
                        for th in [0.02, 0.05, 0.10, 0.20]])
    dca.to_csv(OUT / "decision_curve.csv", index=False)

    # Second-look alert: after the nurse assigns Level 3-5, flag the patients the model considers at highest risk.
    # Cut-offs are fixed on development data (out-of-fold risks) and applied unchanged to 2022.
    dev_low, te_low = y_dev >= 2, y_te >= 2
    dev_risk = osaved["oof_with_nurse__critical"][dev_low]
    alert_rows = []
    for target in [0.05, 0.10, 0.20]:
        cutoff = float(np.quantile(dev_risk, 1 - target))
        e, lo, hi = md.cluster_bootstrap(lambda y, r: md.alert_metrics(y, r, cutoff), h_te[te_low], crit[te_low], risk_nurse["critical"][te_low])
        alert_rows.append({"planned alert rate": f"{target:.0%}", "risk cut-off": f"{cutoff:.1%}",
                           "alerts per 100 Level 3-5 patients": f"{100 * e[0]:.1f} ({100 * lo[0]:.1f} to {100 * hi[0]:.1f})",
                           "critical patients caught": with_ci(e[1], lo[1], hi[1]), "alerts that are critical": with_ci(e[2], lo[2], hi[2]),
                           "alerts per critical patient found": float(1 / e[2])})
    alerts = pd.DataFrame(alert_rows); alerts.to_csv(OUT / "second_look_alert.csv", index=False)
    # The same alert (10% planned rate, one cut-off for everyone) by age group
    cutoff, age_te = float(np.quantile(dev_risk, 0.90)), pd.to_numeric(lab_te.AGE).to_numpy()
    alert_age = []
    for label, m in [("under 18", age_te < 18), ("18-64", (age_te >= 18) & (age_te < 65)), ("65 and over", age_te >= 65)]:
        m = m & te_low
        rate, caught, precise = md.alert_metrics(crit[m], risk_nurse["critical"][m], cutoff)
        alert_age.append({"age": label, "Level 3-5 patients": int(m.sum()), "critical among them": int(crit[m].sum()),
                          "alerts per 100 patients": 100 * rate, "critical patients caught": caught, "alerts that are critical": precise})
    alert_age = pd.DataFrame(alert_age); alert_age.to_csv(OUT / "second_look_alert_by_age.csv", index=False)
    # Would age-specific cut-offs do better? All cut-offs come from development data.
    band_of = lambda a: np.select([a < 18, a < 65], [0, 1], 2)
    b_dev, b_te = band_of(pd.to_numeric(lab[dev].AGE).to_numpy())[dev_low], band_of(age_te)[te_low]
    r_te, c_te = risk_nurse["critical"][te_low], crit[te_low]
    policies = {"one cut-off for everyone (used)": [cutoff] * 3,
                "same alert rate in every age group": [float(np.quantile(dev_risk[b_dev == b], 0.90)) for b in range(3)],
                "one cut-off, 65 and over capped at 20 alerts per 100": [cutoff, cutoff, max(cutoff, float(np.quantile(dev_risk[b_dev == 2], 0.80)))]}
    fired = {p: r_te >= np.asarray(cuts)[b_te] for p, cuts in policies.items()}
    # the capped policy's alert volume, spent with one cut-off instead
    volume = int(fired["one cut-off, 65 and over capped at 20 alerts per 100"].sum())
    fired[f"one cut-off for everyone, raised to the capped policy's {volume} alerts"] = r_te >= np.sort(r_te)[-volume]
    base_fired = fired["one cut-off for everyone (used)"]
    policy_rows = []
    for p, f in fired.items():
        d = md.cluster_bootstrap(lambda c, a, b: b[c].mean() - a[c].mean(), h_te[te_low], c_te, base_fired, f)
        policy_rows.append({"alert policy": p, "alerts per 100 patients": 100 * f.mean(), "critical patients caught": f[c_te].mean(),
                            "alerts that are critical": c_te[f].mean(), "caught, 65 and over": f[c_te & (b_te == 2)].mean(),
                            "alerts per 100, 65 and over": 100 * f[b_te == 2].mean(),
                            "change in caught vs one cut-off": "-" if f is base_fired else with_ci(*d, signed=True)})
    alert_policies = pd.DataFrame(policy_rows); alert_policies.to_csv(OUT / "second_look_alert_policies.csv", index=False)

    # Outcome-based under-triage: patients with a bad outcome who were given a low-priority level (3-5)
    low_rows = []
    for o in ["critical", "admitted"]:
        m = outcome[o].to_numpy()[~dev] == 1
        for label, lv in [("nurse", y_te), ("model, most likely level", base), (f"model, {rule}", decide(p_te))]:
            e, lo, hi = md.cluster_bootstrap(lambda x: np.mean(x >= 2), h_te[m], lv[m])
            low_rows.append({"outcome": o, "patients": int(m.sum()), "triaged by": label, "given Level 3-5": with_ci(e, lo, hi)})
    low = pd.DataFrame(low_rows); low.to_csv(OUT / "outcome_undertriage.csv", index=False)

    # Hidden risk: within the nurse's Level 3, does the outcome model separate patients?
    l3 = y_te == 2
    third = pd.qcut(risk["admitted"][l3], 3, labels=["lowest third", "middle third", "highest third"])
    hidden = pd.DataFrame({"admission risk (model)": third, "admitted": outcome.admitted.to_numpy()[~dev][l3],
                           "critical": outcome.critical.to_numpy()[~dev][l3]}).groupby("admission risk (model)", observed=True).agg(
        visits=("admitted", "size"), admitted_pct=("admitted", lambda s: 100 * s.mean()), critical_pct=("critical", lambda s: 100 * s.mean())).round(1).reset_index()
    hidden.to_csv(OUT / "nurse_level3_by_risk.csv", index=False)
    lines += ["## 4 Outcomes", "",
              "Critical = critical care unit, operating room, cath lab, or death. Admitted = admission, observation unit or transfer. "
              f"Outcome models are trained on all {dev_all.sum():,} development visits, with or without a triage level, and tested on 2022.", "",
              table(auc), "", "Calibration of the outcome models on all 2022 visits (slope 1 and intercept 0 are perfect). "
              "The risks are recalibrated on the two most recent development years:", "", table(ocal), "",
              "Decision curve, critical outcome: net benefit per 1,000 patients of each way of deciding whom to act on:", "", table(dca), "",
              f"Second-look alert. Of the {int(crit.sum())} patients with a critical outcome in 2022, {int(crit[te_low].sum())} were given "
              f"Level 3-5 by the nurse. The alert flags Level 3-5 patients whose risk (outcome model + nurse level) passes a cut-off fixed on development data:", "",
              table(alerts), "", "The 10% alert by age group (one cut-off for everyone):", "", table(alert_age), "",
              "Age-specific cut-offs compared with one cut-off:", "", table(alert_policies), "",
              "Outcome-based under-triage (share of patients with the outcome who were given Level 3-5):", "", table(low), "",
              "Patients the nurse placed at Level 3 in 2022, split by the admission model's risk:", "", table(hidden), ""]

    # ================= 5 fairness
    print("5 fairness ...")
    num = lambda c: pd.to_numeric(lab_te[c])
    groups = {"all": num("AGE") >= 0, "age under 18": num("AGE") < 18, "age 18-64": num("AGE").between(18, 64), "age 65+": num("AGE") >= 65,
              "female": num("SEX") == 1, "male": num("SEX") == 2,
              **{n: num("RACERETH") == c for c, n in {1: "non-Hispanic White", 2: "non-Hispanic Black", 3: "Hispanic", 4: "non-Hispanic other"}.items()},
              **{f"payer: {n}": num("PAYTYPER") == c for c, n in {1: "private", 2: "Medicare", 3: "Medicaid/CHIP", 5: "self-pay"}.items()}}
    adm, pred_rule = outcome.admitted.to_numpy()[~dev], decide(p_te)
    fair = []
    for g, mask in groups.items():
        m = mask.to_numpy()
        d = md.decision_metrics(y_te[m], pred_rule[m])
        fair.append({"group": g, "visits": int(m.sum()), "mean nurse level": float(y_te[m].mean() + 1), "mean model level": float(pred_rule[m].mean() + 1),
                     "undertriage": d["undertriage"], "overtriage": d["overtriage"], "high_acuity_sensitivity": d["high_acuity_sensitivity"],
                     "critical outcomes": int(crit[m].sum()), "critical AUC": float(roc_auc_score(crit[m], risk["critical"][m])),
                     "critical observed/expected": float(crit[m].mean() / risk["critical"][m].mean()),
                     "admission AUC": float(roc_auc_score(adm[m], risk["admitted"][m])),
                     "admission observed/expected": float(adm[m].mean() / risk["admitted"][m].mean())})
    fair = pd.DataFrame(fair); fair.to_csv(OUT / "fairness.csv", index=False)
    lines += ["## 5 Fairness (2022 test set)", "",
              f"Triage columns use the {rule} level; admission columns use the outcome model. "
              "Race/ethnicity and payer are not model inputs.", "", table(fair), ""]

    # ================= 6 robustness
    print("6 ablation, folds, pooling, conformal ...")
    folds = train.hospital_folds(X_dev, y_dev, hospitals[dev])
    cv_row = lambda label, p: {"setting": label, **md.probability_metrics(y_dev, p),
                               **{k: md.decision_metrics(y_dev, p.argmax(1))[k] for k in ["macro_f1", "weighted_kappa"]},
                               "high_acuity_sensitivity (cost rule)": md.decision_metrics(y_dev, decide(p))["high_acuity_sensitivity"]}
    abl = [cv_row("all features", oof)]
    for group, cols in ft.GROUPS.items():
        kw = dict(numeric=[c for c in ft.NUMERIC_FEATURES if c not in cols], categorical=[c for c in ft.CATEGORICAL_FEATURES if c not in cols],
                  text=[c for c in ft.TEXT_FEATURES if c not in cols])
        abl.append(cv_row(f"without {group}", train.oof_proba(lambda: md.build(name, params, **kw), X_dev, y_dev, folds)))
    abl = pd.DataFrame(abl); abl.to_csv(OUT / "ablation.csv", index=False)

    random_folds = list(StratifiedKFold(train.N_SPLITS, shuffle=True, random_state=md.SEED).split(X_dev, y_dev))
    fold_cmp = pd.DataFrame([cv_row("hospitals held out (used)", oof),
                             cv_row("random folds (hospitals shared)", train.oof_proba(lambda: md.build(name, params), X_dev, y_dev, random_folds))])
    fold_cmp.to_csv(OUT / "fold_comparison.csv", index=False)

    pool = []
    for start in [2021, 2019, 2017, 2015]:
        m = dev & (lab.YEAR >= start).to_numpy()
        p = fit_predict(X[m], y0[m], X_te)
        pool.append({"training years": f"{start}-2021" if start < 2021 else "2021", "training visits": int(m.sum()),
                     "Level 1 training visits": int((y0[m] == 0).sum()), **md.probability_metrics(y_te, p),
                     **{k: md.decision_metrics(y_te, decide(p))[k] for k in ["macro_f1", "weighted_kappa", "high_acuity_sensitivity"]}})
    pool = pd.DataFrame(pool); pool.to_csv(OUT / "pooling_years.csv", index=False)

    # Temporal validation: train on every year before the test year, for each of the last five years
    osel = json.loads((train.OUT / "outcome_selection.json").read_text())["best_params"]
    rolling = []
    for year in range(2018, data.TEST_YEAR + 1):
        tr, te = (lab.YEAR < year).to_numpy(), (lab.YEAR == year).to_numpy()
        p = fit_predict(X[tr], y0[tr], X[te])
        row = {"test year": year, "training visits": int(tr.sum()), "log_loss": md.probability_metrics(y0[te], p)["log_loss"],
               "weighted_kappa": md.decision_metrics(y0[te], p.argmax(1))["weighted_kappa"],
               "high_acuity_sensitivity (cost rule)": md.decision_metrics(y0[te], decide(p))["high_acuity_sensitivity"]}
        tr, te = (allv.YEAR < year).to_numpy(), (allv.YEAR == year).to_numpy()
        for o in ["critical", "admitted"]:
            t = out_all[o].to_numpy()
            r = md.build(name, osel[o]).fit(X_all[tr], t[tr]).predict_proba(X_all[te])[:, 1]
            row[f"{o} AUC"] = float(roc_auc_score(t[te], r))
            row[f"{o} observed/expected"] = float(t[te].mean() / r.mean())
        rolling.append(row)
    rolling = pd.DataFrame(rolling); rolling.to_csv(OUT / "temporal_validation.csv", index=False)

    # Geographic validation: hold out one US region entirely, train on the other three (2015-2021), test on it in 2022.
    # No hospital from the tested region is ever seen, so this is the closest this survey allows to external validation.
    region_all, region_lab = pd.to_numeric(allv.REGION).to_numpy(), pd.to_numeric(lab.REGION).to_numpy()
    regions = []
    for code, label in {1: "Northeast", 2: "Midwest", 3: "South", 4: "West"}.items():
        tr, te = dev & (region_lab != code), ~dev & (region_lab == code)
        p = fit_predict(X[tr], y0[tr], X[te])
        row = {"held-out region": label, "2022 visits": int((te_all & (region_all == code)).sum()),
               "weighted_kappa": md.decision_metrics(y0[te], p.argmax(1))["weighted_kappa"]}
        tr, te = dev_all & (region_all != code), te_all & (region_all == code)
        for o in ["critical", "admitted"]:
            t = out_all[o].to_numpy()
            r = md.build(name, osel[o]).fit(X_all[tr], t[tr]).predict_proba(X_all[te])[:, 1]
            row[f"{o} events"] = int(t[te].sum())
            row[f"{o} AUC"] = float(roc_auc_score(t[te], r))
            row[f"{o} AUC, model trained on all regions"] = float(roc_auc_score(t[te], osaved[f"test__{o}"][(region_all == code)[te_all]]))
            row[f"{o} observed/expected"] = float(t[te].mean() / r.mean())
        regions.append(row)
    regions = pd.DataFrame(regions); regions.to_csv(OUT / "region_validation.csv", index=False)

    # National estimates: the same 2022 results weighted to the US and with intervals that follow the survey design
    design = lambda d: (pd.to_numeric(d.CSTRATM).to_numpy(), pd.to_numeric(d.CPSUM).to_numpy(), pd.to_numeric(d.PATWT).to_numpy())
    te_visits = allv[te_all]
    wauc = lambda y, s, w: roc_auc_score(y, s, sample_weight=w)
    national_rows = []
    for label, frame, fn, arrays in [
        ("Critical-outcome AUC, outcome model (all visits)", te_visits, wauc, (out_all.critical.to_numpy()[te_all], osaved["test__critical"])),
        ("Admission AUC, outcome model (all visits)", te_visits, wauc, (out_all.admitted.to_numpy()[te_all], osaved["test__admitted"])),
        ("Critical-outcome AUC, nurse triage level", lab_te, wauc, (crit.astype(int), -nurse_te)),
        ("Critical-outcome AUC, outcome model + nurse level", lab_te, wauc, (crit.astype(int), risk_nurse["critical"])),
        ("Weighted kappa, most likely level", lab_te, lambda y, p, w: md.decision_metrics(y, p, w)["weighted_kappa"], (y_te, base)),
        ("Under-triage, cost-sensitive level", lab_te, lambda y, p, w: md.decision_metrics(y, p, w)["undertriage"], (y_te, decide(p_te))),
        ("Critical outcome, share of all visits", te_visits, lambda y, w: np.average(y, weights=w), (out_all.critical.to_numpy()[te_all],)),
    ]:
        e, lo, hi = md.survey_bootstrap(fn, *design(frame), *arrays)
        national_rows.append({"measure": label, "sample estimate": float(fn(*arrays, np.ones(len(frame)))), "national estimate (95% CI)": with_ci(e, lo, hi)})
    national_design = pd.DataFrame(national_rows); national_design.to_csv(OUT / "national_estimates.csv", index=False)

    # What drives the predictions: mean absolute SHAP value per input (one-hot columns summed back to their feature)
    sample =X_all[te_all].sample(3000, random_state=md.SEED)
    shares = {}
    for label, Xf, yf, prm in [("triage level", X_dev, y_dev, params), ("critical outcome", X_all[dev_all], out_all.critical.to_numpy()[dev_all], osel["critical"]),
                               ("hospital admission", X_all[dev_all], out_all.admitted.to_numpy()[dev_all], osel["admitted"])]:
        pipe = md.build(name, prm).fit(Xf, yf)
        packed = pipe[:-1].transform(sample)
        raw = pipe[-1].get_booster().predict(xgboost.DMatrix(packed), pred_contribs=True)
        contrib = np.abs(raw)
        if label == "critical outcome":
            # The standard SHAP summary plot: one dot per visit and model column, coloured by the column's value
            columns = ["word: " + c[5:] if c.startswith("txt__") else c.split("__", 1)[1].replace("missingindicator_", "not recorded: ")
                       for c in pipe[0].get_feature_names_out()]
            shap.summary_plot(raw[:, :-1], features=packed.toarray(), feature_names=columns, max_display=15, show=False, plot_size=(7, 5))
            plt.title("SHAP summary, critical-outcome model (3,000 visits from 2022)", fontsize=10)
            plt.savefig(OUT / "shap_summary.png", dpi=150, bbox_inches="tight"); plt.close()
        per_column = contrib.reshape(-1, contrib.shape[-1]).mean(0)[:-1]                 # last entry is the bias term
        owner = []
        for col in pipe[0].get_feature_names_out():
            block, col = col.split("__", 1)
            col = col.replace("missingindicator_", "")
            owner.append("REASON_WORDS" if block == "txt" else
                         next((f for f in sorted(ft.FEATURES, key=len, reverse=True) if col == f or col.startswith(f + "_")), col))
        by_feature = pd.Series(per_column).groupby(owner).sum()
        shares[label] = 100 * by_feature / by_feature.sum()
    attribution = pd.DataFrame(shares).fillna(0).sort_values("critical outcome", ascending=False).round(1).rename_axis("feature").reset_index()
    attribution.to_csv(OUT / "attribution.csv", index=False)
    top = attribution.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.barh(top.feature, top["critical outcome"], color="#3a7ca5")
    ax.set_xlabel("share of total attribution (%)"); ax.set_title("What drives the critical-outcome risk (mean |SHAP|)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "attribution.png", dpi=150); plt.close(fig)

    conf = []
    for alpha in [0.10, 0.20]:
        sets = md.conformal_sets(p_te, md.conformal_thresholds(oof, y_dev, alpha))
        covered, size = sets[np.arange(len(y_te)), y_te], sets.sum(1)
        conf.append({"target coverage": f"{1 - alpha:.0%}", "coverage_%": 100 * covered.mean(),
                     **{f"L{k + 1} coverage_%": 100 * covered[y_te == k].mean() for k in range(md.K)},
                     "mean set size": size.mean(), "single-level sets_%": 100 * (size == 1).mean()})
    conf = pd.DataFrame(conf).round(2); conf.to_csv(OUT / "conformal.csv", index=False)
    lines += ["## 6 Robustness", "", "Feature-group ablation (development set, hospitals held out):", "", table(abl), "",
              "Random folds vs hospital folds (development set):", "", table(fold_cmp), "",
              "Effect of pooling more years (tested on 2022):", "", table(pool), "",
              "Temporal validation (trained on every year before the test year; risks as trained, before recalibration):", "", table(rolling), "",
              "Geographic validation (one US region held out of training entirely, tested on that region in 2022):", "", table(regions), "",
              "National estimates for 2022 (survey weights; intervals resample sampling units within strata):", "", table(national_design), "",
              "Share of total attribution by input, mean absolute SHAP value on 3,000 visits from 2022 (top 15 for critical outcome):", "",
              table(attribution.head(15)), "",
              "Class-conditional conformal sets, thresholds from development out-of-fold probabilities, tested on 2022:", "", table(conf), ""]

    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\ndone in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
