"""Advanced analysis for the thesis (run after train_models.py):

  Part 1  Outcome-based validation: does the model's urgency agree with what really happened
          to the patient (critical care, operating room, cath lab, death, hospital admission)?
          Outcomes are NEVER model inputs; they are only used to judge the predictions.
  Part 2  Safety: (a) cost-sensitive decisions that penalise under-triage,
          (b) an ordinal model that uses the order of the levels (Frank & Hall),
          (c) conformal prediction sets with a 90% coverage guarantee for every level.
  Part 3  Statistics: bootstrap 95% CIs, paired tests, repeated cross-validation,
          and survey-weighted (PATWT) national estimates.

Run:  python advanced_analysis.py      -> outputs/advanced/*.csv, *.png, report.md, models/safety.json
"""
from __future__ import annotations

import json
import time
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.utils.class_weight import compute_sample_weight

import prepare_data as prep
import train_models as tm

warnings.filterwarnings("ignore")
SEED = tm.SEED
HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "advanced"; OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(SEED)
N_BOOT = 2000
ALPHA_CONFORMAL = 0.10          # 90% coverage target
K = len(prep.LEVELS)


# ------------------------------------------------------------------ helpers
def best_params(model: str) -> dict:
    comp = pd.read_csv(HERE / "outputs" / "model_comparison.csv").set_index("model")
    return {f"model__{k}": v for k, v in json.loads(comp.loc[model, "best_params"]).items()}


def make_pipe(model: str = "XGBoost", est=None) -> Pipeline:
    spec = tm.MODELS_TO_TRY[model]
    pipe = Pipeline([("prep", tm.preprocessor(spec["scale"])), ("model", clone(est if est is not None else spec["est"]))])
    return pipe.set_params(**best_params(model))


def fit(pipe: Pipeline, X, y0, model: str = "XGBoost") -> Pipeline:
    if tm.MODELS_TO_TRY[model].get("weights"):
        return pipe.fit(X, y0, model__sample_weight=compute_sample_weight("balanced", y0))
    return pipe.fit(X, y0)


def oof_proba(X, y0, predict_fn, n_splits=5, seed=SEED) -> np.ndarray:
    """Out-of-fold class probabilities: every row is predicted by a model that never saw it."""
    out = np.zeros((len(X), K))
    for tr, te in StratifiedKFold(n_splits, shuffle=True, random_state=seed).split(X, y0):
        out[te] = predict_fn(X.iloc[tr], y0.iloc[tr], X.iloc[te])
    return out


def xgb_predict(Xtr, ytr0, Xte):
    return fit(make_pipe(), Xtr, ytr0).predict_proba(Xte)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def bootstrap_ci(fn, *arrays, n=N_BOOT) -> tuple[float, float, float]:
    """Point estimate and percentile 95% CI by resampling visits with replacement."""
    m = len(arrays[0])
    est = fn(*arrays)
    vals = []
    for _ in range(n):
        i = RNG.integers(0, m, m)
        try:
            vals.append(fn(*(a[i] for a in arrays)))
        except ValueError:
            continue
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return est, lo, hi


def md(df: pd.DataFrame) -> str:
    """DataFrame -> markdown table (no extra dependency)."""
    cols = [str(c) for c in df.columns]
    fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)
    rows = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    rows += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


# ------------------------------------------------------------------ decision rules (Part 2)
def cost_matrix(under_weight: float) -> np.ndarray:
    """cost[true, pred]: distance in levels; under-triage (pred less urgent = higher number) costs more."""
    t, p = np.meshgrid(np.arange(K), np.arange(K), indexing="ij")
    return np.where(p > t, under_weight * (p - t), (t - p)).astype(float)


def cost_sensitive_predict(proba: np.ndarray, under_weight: float) -> np.ndarray:
    """Choose the level with the lowest expected cost instead of the highest probability (Bayes decision)."""
    return (proba @ cost_matrix(under_weight)).argmin(axis=1)


def ordinal_predict(Xtr, ytr0, Xte) -> np.ndarray:
    """Frank & Hall (2001): K-1 binary XGBoost models for P(level > k); class probabilities by differences."""
    w = compute_sample_weight("balanced", ytr0)
    gt = np.zeros((len(Xte), K - 1))
    for k in range(K - 1):
        pipe = make_pipe()
        pipe.set_params(model__objective="binary:logistic", model__eval_metric="logloss")
        pipe.fit(Xtr, (ytr0 > k).astype(int), model__sample_weight=w)
        gt[:, k] = pipe.predict_proba(Xte)[:, 1]
    gt = np.minimum.accumulate(gt, axis=1)                       # keep P(>k) non-increasing in k
    p = np.column_stack([1 - gt[:, 0], gt[:, :-1] - gt[:, 1:], gt[:, -1]])
    p = np.clip(p, 0, None)
    return p / p.sum(axis=1, keepdims=True)


def conformal_thresholds(cal_proba: np.ndarray, cal_y0: np.ndarray, alpha: float) -> np.ndarray:
    """Class-conditional (Mondrian) split conformal with score 1 - p(true level).

    Gives >= 1 - alpha coverage separately for every level, including the rare Level 1."""
    q = np.zeros(K)
    for k in range(K):
        s = np.sort(1 - cal_proba[cal_y0 == k, k])
        n = len(s)
        rank = int(np.ceil((n + 1) * (1 - alpha))) - 1
        q[k] = s[min(rank, n - 1)]
    return q


def conformal_sets(proba: np.ndarray, q: np.ndarray) -> np.ndarray:
    return (1 - proba) <= q          # boolean [n, K]: level k is in the set


# ------------------------------------------------------------------ metrics
def macro_f1(y, p, w=None):
    return f1_score(y, p, average="macro", labels=list(range(K)), sample_weight=w)


def summary(y0, p0, w=None) -> dict:
    y0, p0 = np.asarray(y0), np.asarray(p0)
    w = np.ones(len(y0)) if w is None else np.asarray(w)
    out = {"accuracy": np.average(y0 == p0, weights=w), "macro_f1": macro_f1(y0, p0, w),
           "undertriage": np.average(p0 > y0, weights=w), "overtriage": np.average(p0 < y0, weights=w),
           "mean_abs_error_levels": np.average(np.abs(p0 - y0), weights=w)}
    for k in range(K):
        m = y0 == k
        out[f"recall_L{k + 1}"] = np.average(p0[m] == k, weights=w[m]) if m.any() else np.nan
    m = y0 <= 1
    out["recall_L1_or_L2_as_L1_or_L2"] = np.average(p0[m] <= 1, weights=w[m])
    return out


def mcnemar_exact(correct_a: np.ndarray, correct_b: np.ndarray) -> tuple[int, int, float]:
    b = int(np.sum(correct_a & ~correct_b)); c = int(np.sum(~correct_a & correct_b))
    p = stats.binomtest(min(b, c), b + c, 0.5).pvalue if b + c else 1.0
    return b, c, p


def corrected_paired_t(diffs: np.ndarray, n_train: int, n_test: int) -> tuple[float, float]:
    """Nadeau & Bengio (2003) corrected resampled t-test for repeated CV score differences."""
    j = len(diffs)
    var = np.var(diffs, ddof=1) * (1 / j + n_test / n_train)
    t = np.mean(diffs) / np.sqrt(var) if var > 0 else np.inf
    return t, 2 * stats.t.sf(abs(t), j - 1)


# ------------------------------------------------------------------ main
def main() -> None:
    t0 = time.time()
    X, y, raw = prep.load_dataset()
    lab = raw[raw[prep.TARGET].isin(prep.LEVELS)].reset_index(drop=True)
    y0 = y - 1
    num = lambda c: pd.to_numeric(lab[c], errors="coerce")
    critical = ((num("ADMIT").isin([1, 3, 5])) | (num("DIEDED") == 1) | (num("DOA") == 1) | (num("HDSTAT") == 2)).astype(int)
    admitted = ((num("ADMITHOS") == 1) | (num("OBSHOS") == 1) | (num("TRANOTH") == 1)).astype(int)
    patwt = num("PATWT").to_numpy()
    lines = ["# Advanced analysis report", "",
             f"Labelled visits: {len(X):,}. Critical outcome (critical care unit, operating room, cath lab, "
             f"or death in ED/hospital): {critical.sum()} visits. Hospital admission or transfer: {admitted.sum()}.", ""]

    # ================= PART 1: outcome-based validation (out-of-fold over ALL labelled visits)
    print("Part 1: out-of-fold predictions for all visits ...")
    P_all = oof_proba(X, y0, xgb_predict)
    exp_level = P_all @ np.arange(1, K + 1)                     # expected level (lower = more urgent)
    pred_all = P_all.argmax(1) + 1

    auc_rows = []
    for name, out in [("critical outcome", critical.to_numpy()), ("hospital admission", admitted.to_numpy())]:
        nurse = -y.to_numpy().astype(float); model = -exp_level
        a_n = bootstrap_ci(lambda o, s: roc_auc_score(o, s), out, nurse)
        a_m = bootstrap_ci(lambda o, s: roc_auc_score(o, s), out, model)
        d = bootstrap_ci(lambda o, s1, s2: roc_auc_score(o, s2) - roc_auc_score(o, s1), out, nurse, model)
        auc_rows.append({"outcome": name, "events": int(out.sum()),
                         "AUC nurse level": f"{a_n[0]:.3f} ({a_n[1]:.3f}-{a_n[2]:.3f})",
                         "AUC model": f"{a_m[0]:.3f} ({a_m[1]:.3f}-{a_m[2]:.3f})",
                         "difference (model - nurse)": f"{d[0]:+.3f} ({d[1]:+.3f} to {d[2]:+.3f})"})
    auc = pd.DataFrame(auc_rows); auc.to_csv(OUT / "outcome_auc.csv", index=False)

    rel = np.sign(pred_all - y.to_numpy())                       # -1 model more urgent, 0 agree, +1 model less urgent
    grp = pd.Series(np.select([rel < 0, rel == 0], ["model MORE urgent than nurse", "model agrees"], "model LESS urgent than nurse"))
    dis_rows = []
    for g in ["model MORE urgent than nurse", "model agrees", "model LESS urgent than nurse"]:
        m = (grp == g).to_numpy()
        for name, out in [("critical", critical.to_numpy()), ("admitted", admitted.to_numpy())]:
            k, n = int(out[m].sum()), int(m.sum())
            lo, hi = wilson(k, n)
            dis_rows.append({"group": g, "outcome": name, "visits": n, "events": k, "rate_%": 100 * k / n,
                             "ci_low_%": 100 * lo, "ci_high_%": 100 * hi,
                             "national_weighted_rate_%": 100 * np.average(out[m], weights=patwt[m])})
    dis = pd.DataFrame(dis_rows); dis.to_csv(OUT / "outcome_by_disagreement.csv", index=False)

    # The key comparison: patients the NURSE put at Level 3, split by what the model said
    l3_rows = []
    for label, m in [("model says 1-2", (y == 3) & (pred_all <= 2)), ("model says 3", (y == 3) & (pred_all == 3)),
                     ("model says 4-5", (y == 3) & (pred_all >= 4))]:
        m = m.to_numpy()
        for name, out in [("critical", critical.to_numpy()), ("admitted", admitted.to_numpy())]:
            k, n = int(out[m].sum()), int(m.sum()); lo, hi = wilson(k, n)
            l3_rows.append({"nurse Level 3, ": label, "outcome": name, "visits": n, "events": k,
                            "rate_%": 100 * k / n, "ci_low_%": 100 * lo, "ci_high_%": 100 * hi})
    l3 = pd.DataFrame(l3_rows); l3.to_csv(OUT / "nurse_level3_by_model.csv", index=False)
    tab = l3.pivot(index="nurse Level 3, ", columns="outcome", values="events")
    tab_n = l3.groupby("nurse Level 3, ").visits.first()
    hi_m, mid = "model says 1-2", "model says 3"
    chi = {}
    for o in ["critical", "admitted"]:
        table = [[tab.loc[hi_m, o], tab_n[hi_m] - tab.loc[hi_m, o]], [tab.loc[mid, o], tab_n[mid] - tab.loc[mid, o]]]
        chi[o] = stats.fisher_exact(table)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, o, colr in [(axes[0], "critical", "#e4572e"), (axes[1], "admitted", "#3a7ca5")]:
        d = l3[l3.outcome == o]
        ax.bar(d["nurse Level 3, "], d["rate_%"], color=colr,
               yerr=[d["rate_%"] - d["ci_low_%"], d["ci_high_%"] - d["rate_%"]], capsize=4)
        for i, r in enumerate(d.itertuples()):
            ax.text(i, r[7] + 0.5, f"{r[5]:.1f}%\n(n={r[3]:,})", ha="center", fontsize=8)
        ax.set_title(f"{'Critical outcome' if o == 'critical' else 'Hospital admission'} rate", fontsize=10)
        ax.set_ylabel("% of visits"); ax.set_ylim(0, d["ci_high_%"].max() * 1.35)
    fig.suptitle("Patients the nurse triaged as Level 3, split by the model's level (out-of-fold, 95% CI)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "nurse_level3_outcomes.png", dpi=150); plt.close(fig)

    lines += ["## Part 1: outcome-based validation", "",
              "Out-of-fold predictions for all labelled visits (each visit predicted by a model that never saw it). "
              "Urgency score = expected level from the model's probabilities. AUC with bootstrap 95% CI.", "",
              md(auc), "",
              "Outcome rates when the model and the nurse disagree:", "",
              md(dis.round(1)), "",
              "Patients the nurse placed at Level 3, by the model's level:", "",
              md(l3.round(1)), "",
              f"Fisher exact test, 'model says 1-2' vs 'model says 3' within nurse Level 3: "
              f"critical OR = {chi['critical'][0]:.2f}, p = {chi['critical'][1]:.2g}; "
              f"admission OR = {chi['admitted'][0]:.2f}, p = {chi['admitted'][1]:.2g}.", ""]

    # ================= PART 2: safety (fixed train/test split, same as train_models.py)
    print("Part 2: safety decisions, ordinal model, conformal sets ...")
    idx_tr, idx_te = train_test_split(np.arange(len(X)), test_size=0.2, stratify=y, random_state=SEED)
    X_tr, X_te, y_tr0, y_te0 = X.iloc[idx_tr], X.iloc[idx_te], y0.iloc[idx_tr], y0.iloc[idx_te]
    w_te = patwt[idx_te]

    oof_tr = oof_proba(X_tr, y_tr0, xgb_predict)                    # for tuning + conformal calibration
    P_te = fit(make_pipe(), X_tr, y_tr0).predict_proba(X_te)
    oof_tr_ord = oof_proba(X_tr, y_tr0, ordinal_predict)
    P_te_ord = ordinal_predict(X_tr, y_tr0, X_te)

    # (a) tune the under-triage weight on TRAINING out-of-fold predictions only
    base_f1 = macro_f1(y_tr0, oof_tr.argmax(1))
    sweep = []
    for uw in [1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0]:
        p = cost_sensitive_predict(oof_tr, uw)
        s = summary(y_tr0, p); s["under_weight"] = uw; sweep.append(s)
    sweep = pd.DataFrame(sweep); sweep.to_csv(OUT / "cost_weight_sweep_train_oof.csv", index=False)
    ok = sweep[sweep.macro_f1 >= base_f1 - 0.02]                    # rule: give up at most 0.02 macro-F1
    chosen_uw = float(ok.sort_values(["undertriage", "under_weight"]).iloc[0].under_weight)

    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(sweep.under_weight, 100 * sweep.undertriage, "o-", color="#e4572e", label="under-triage %")
    ax.plot(sweep.under_weight, 100 * sweep.overtriage, "o-", color="#3a7ca5", label="over-triage %")
    ax.plot(sweep.under_weight, 100 * sweep.macro_f1, "o-", color="#2a9d8f", label="macro-F1 x100")
    ax.axvline(chosen_uw, ls="--", color="grey"); ax.text(chosen_uw, ax.get_ylim()[1] * 0.95, f" chosen {chosen_uw}", fontsize=8)
    ax.set_xlabel("cost of under-triage relative to over-triage"); ax.set_ylabel("%"); ax.legend(fontsize=8)
    ax.set_title("Cost-sensitive decision: trade-off (training out-of-fold)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "cost_tradeoff.png", dpi=150); plt.close(fig)

    # (c) conformal thresholds from training out-of-fold probabilities (cross-conformal)
    q = conformal_thresholds(oof_tr, y_tr0.to_numpy(), ALPHA_CONFORMAL)
    sets = conformal_sets(P_te, q)
    yt = y_te0.to_numpy()
    covered = sets[np.arange(len(yt)), yt]
    size = sets.sum(1)
    conf_rows = [{"level": "all", "visits": len(yt), "coverage_%": 100 * covered.mean(), "mean_set_size": size.mean(),
                  "single_level_%": 100 * (size == 1).mean()}]
    for k in range(K):
        m = yt == k
        conf_rows.append({"level": f"{k + 1} {prep.LEVEL_NAMES[k + 1]}", "visits": int(m.sum()), "coverage_%": 100 * covered[m].mean(),
                          "mean_set_size": size[m].mean(), "single_level_%": 100 * (size[m] == 1).mean()})
    conf = pd.DataFrame(conf_rows); conf.to_csv(OUT / "conformal_test.csv", index=False)
    set_sizes = pd.Series(size).value_counts().sort_index()

    # ================= PART 3: statistics on the test set
    print("Part 3: bootstrap CIs, paired tests, repeated CV ...")
    preds = {"XGBoost (most likely level)": P_te.argmax(1),
             f"XGBoost cost-sensitive (under-triage x{chosen_uw})": cost_sensitive_predict(P_te, chosen_uw),
             "Ordinal XGBoost (Frank & Hall)": P_te_ord.argmax(1),
             f"Ordinal + cost-sensitive (x{chosen_uw})": cost_sensitive_predict(P_te_ord, chosen_uw)}
    ci_rows = []
    for name, p in preds.items():
        row = {"method": name}
        for met, fn in [("macro_f1", lambda a, b: macro_f1(a, b)), ("accuracy", lambda a, b: np.mean(a == b)),
                        ("undertriage", lambda a, b: np.mean(b > a)), ("overtriage", lambda a, b: np.mean(b < a)),
                        ("recall_L1", lambda a, b: np.mean(b[a == 0] == 0)),
                        ("L1/L2 kept as L1/L2", lambda a, b: np.mean(b[a <= 1] <= 1))]:
            e, lo, hi = bootstrap_ci(fn, yt, p)
            row[met] = f"{e:.3f} ({lo:.3f}-{hi:.3f})"
        wsum = summary(yt, p, w_te)
        row["national macro_f1 (PATWT)"] = f"{wsum['macro_f1']:.3f}"
        row["national undertriage (PATWT)"] = f"{wsum['undertriage']:.3f}"
        ci_rows.append(row)
    ci = pd.DataFrame(ci_rows); ci.to_csv(OUT / "test_metrics_with_ci.csv", index=False)

    base_p = preds["XGBoost (most likely level)"]
    paired = []
    for name, p in list(preds.items())[1:]:
        b, c, pv = mcnemar_exact(base_p == yt, p == yt)
        d_u = bootstrap_ci(lambda a, x1, x2: np.mean(x2 > a) - np.mean(x1 > a), yt, base_p, p)
        d_f = bootstrap_ci(lambda a, x1, x2: macro_f1(a, x2) - macro_f1(a, x1), yt, base_p, p)
        paired.append({"compared with XGBoost (most likely level)": name,
                       "McNemar: only baseline right / only this right": f"{b} / {c}", "McNemar p": f"{pv:.3g}",
                       "change in under-triage": f"{d_u[0]:+.3f} ({d_u[1]:+.3f} to {d_u[2]:+.3f})",
                       "change in macro-F1": f"{d_f[0]:+.3f} ({d_f[1]:+.3f} to {d_f[2]:+.3f})"})
    paired = pd.DataFrame(paired); paired.to_csv(OUT / "paired_tests.csv", index=False)

    # Repeated 5x5 stratified CV for the four algorithms (best settings from train_models.py)
    rcv = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED)
    scores = {m: [] for m in tm.MODELS_TO_TRY}
    for tr, va in rcv.split(X_tr, y_tr0):
        for m in tm.MODELS_TO_TRY:
            pipe = fit(make_pipe(m), X_tr.iloc[tr], y_tr0.iloc[tr], m)
            scores[m].append(macro_f1(y_tr0.iloc[va], pipe.predict(X_tr.iloc[va])))
    n_tr, n_va = int(len(X_tr) * 0.8), int(len(X_tr) * 0.2)
    rcv_rows = []
    for m, s in scores.items():
        s = np.array(s)
        t, pv = corrected_paired_t(np.array(scores["XGBoost"]) - s, n_tr, n_va) if m != "XGBoost" else (np.nan, np.nan)
        rcv_rows.append({"model": m, "macro_f1 mean": s.mean(), "sd": s.std(ddof=1),
                         # Nadeau-Bengio corrected standard error: sd * sqrt(1/J + n_test/n_train)
                         "95% CI low": s.mean() - stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) * np.sqrt(1 / len(s) + n_va / n_tr),
                         "95% CI high": s.mean() + stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) * np.sqrt(1 / len(s) + n_va / n_tr),
                         "XGBoost better? corrected t": t, "p": pv})
    rcv_df = pd.DataFrame(rcv_rows); rcv_df.to_csv(OUT / "repeated_cv.csv", index=False)

    # ------------------------------------------------------------------ report + artefacts for the app
    lines += ["## Part 2: safety", "",
              f"Cost-sensitive decision: choose the level with the lowest expected cost, where under-triage by one level costs "
              f"`w` and over-triage costs 1. `w` tuned on training out-of-fold predictions only (rule: lowest under-triage "
              f"while losing at most 0.02 macro-F1). Chosen w = **{chosen_uw}**.", "",
              md(sweep[["under_weight", "macro_f1", "undertriage", "overtriage", "recall_L1", "recall_L2"]].round(3)), "",
              f"Conformal prediction (class-conditional, target coverage {100 * (1 - ALPHA_CONFORMAL):.0f}% per level), test set:", "",
              md(conf.round(2)), "",
              "Prediction-set sizes on the test set: " + ", ".join(f"{k} level(s): {v}" for k, v in set_sizes.items()), "",
              "## Part 3: statistics", "",
              f"Test set ({len(yt):,} visits), bootstrap 95% CI ({N_BOOT} resamples). 'national' = weighted by PATWT:", "",
              md(ci), "",
              "Paired comparisons on the same test visits:", "", md(paired), "",
              "Repeated 5x5 stratified CV on the training set (macro-F1), Nadeau-Bengio corrected t-test vs XGBoost:", "",
              md(rcv_df.round(4)), ""]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")

    safety = {"under_weight": chosen_uw, "conformal_alpha": ALPHA_CONFORMAL,
              "conformal_thresholds": [float(v) for v in q],
              "note": "cost-sensitive weight and conformal thresholds from training out-of-fold predictions"}
    (HERE / "models" / "safety.json").write_text(json.dumps(safety, indent=2))

    print("\n".join(lines))
    print(f"\ndone in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
