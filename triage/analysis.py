"""Validation of the selected model (run after triage.train).

  1 Cohort        who is in the data, and how visits without a triage level differ
  2 Performance   2022 test metrics for every model, 95% CIs from a hospital-cluster bootstrap
  3 Calibration   do the predicted probabilities match observed frequencies in 2022?
  4 Outcomes      models trained directly on critical outcome / admission, compared with the nurse's level
  5 Fairness      errors by age, sex, race/ethnicity and payer (payer and race are never inputs)
  6 Robustness    feature-group ablation, random vs hospital folds, effect of pooling years, conformal sets

Run:  python -m triage.analysis     -> outputs/analysis/*.csv, *.png, report.md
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
    lab, X, y0, hospitals, dev = train.load()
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
    by_year = by_year.join(levels.rename(columns=lambda l: f"L{l}_%")).round(1).reset_index()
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
    rows, preds = [], {m: saved[f"test__{m}"].argmax(1) for m in md.MODELS}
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
    nurse = (y0 + 1).astype(float)
    X_nurse = X.assign(NURSE_LEVEL=nurse)
    auc_rows, risk = [], {}
    for o in ["critical", "admitted"]:
        t = outcome[o].to_numpy()
        risk[o] = fit_predict(X_dev, t[dev], X_te)[:, 1]
        both = fit_predict(X_nurse[dev], t[dev], X_nurse[~dev], numeric=[*ft.NUMERIC_FEATURES, "NURSE_LEVEL"])[:, 1]
        scores = {"nurse triage level": -nurse[~dev], "triage model, predicted level (5 values)": -(decide(p_te) + 1.0),
                  "triage model, expected level (continuous)": -(p_te @ LEVEL_VALUES),
                  "outcome model (arrival data)": risk[o], "outcome model + nurse level": both}
        for label, s in scores.items():
            a = md.cluster_bootstrap(lambda y, x: [roc_auc_score(y, x), average_precision_score(y, x)], h_te, t[~dev], s)
            d = md.cluster_bootstrap(lambda y, x, ref: roc_auc_score(y, x) - roc_auc_score(y, ref), h_te, t[~dev], s, scores["nurse triage level"])
            auc_rows.append({"outcome": o, "events": int(t[~dev].sum()), "score": label,
                             "AUC": with_ci(a[0][0], a[1][0], a[2][0]), "average precision": with_ci(a[0][1], a[1][1], a[2][1]),
                             "AUC difference vs nurse": "-" if label.startswith("nurse") else with_ci(*d, signed=True)})
    auc = pd.DataFrame(auc_rows); auc.to_csv(OUT / "outcome_auc.csv", index=False)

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
              "Outcome models are trained on 2015-2021 with the same arrival features and tested on 2022.", "", table(auc), "",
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
        kw = dict(numeric=[c for c in ft.NUMERIC_FEATURES if c not in cols], categorical=[c for c in ft.CATEGORICAL_FEATURES if c not in cols])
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
              "Class-conditional conformal sets, thresholds from development out-of-fold probabilities, tested on 2022:", "", table(conf), ""]

    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\ndone in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
