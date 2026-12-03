"""Train and compare the triage-level models.

Design (fixed before looking at the 2022 results):
  development set = NHAMCS 2015-2021, test set = NHAMCS 2022 (a later year, used once)
  tuning          = 5-fold cross-validation with whole hospitals held out (StratifiedGroupKFold)
  selection       = lowest cross-validated log loss (a proper score for probabilities)
  decision rule   = cost-sensitive level; its under-triage weight is the one with the lowest
                    under-triage that keeps over-triage within 35% (the upper bound the American
                    College of Surgeons accepts for trauma triage), found on development
                    out-of-fold probabilities only

Run:  python -m triage.train     -> outputs/model_comparison.csv, tuning.csv, cost_weight_sweep.csv,
                                    probabilities.npz, selection.json
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from . import data, features as ft, modeling as md

OUT = data.ROOT / "outputs"
N_SPLITS = 5
UNDER_WEIGHTS = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0]
OVERTRIAGE_LIMIT = 0.35     # ACS Committee on Trauma: over-triage of 25-35% is acceptable to keep under-triage low


def load(labelled_only: bool = True):
    """Visits of all years: raw rows, features, level 0..4 (-1 = no level recorded), hospital id, development mask.

    The triage-level task needs a recorded level; the outcome task does not, so it passes labelled_only=False."""
    pooled = data.load_pooled()
    d = (pooled[ft.labelled(pooled)] if labelled_only else pooled).reset_index(drop=True)
    y0 = np.where(ft.labelled(d), d[ft.TARGET].astype(int) - 1, -1)
    return d, ft.build_features(d), y0, ft.hospital_id(d).to_numpy(), (d["YEAR"] < data.TEST_YEAR).to_numpy()


def hospital_folds(X, y, hospitals, n_splits: int = N_SPLITS) -> list:
    return list(StratifiedGroupKFold(n_splits, shuffle=True, random_state=md.SEED).split(X, y, hospitals))


def oof_proba(make_model, X, y, folds) -> np.ndarray:
    """Out-of-fold probabilities: every visit is predicted by a model that never saw its hospital."""
    out = np.zeros((len(X), len(np.unique(y))))
    for tr, te in folds:
        out[te] = make_model().fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[te])
    return out


def choose_under_weight(y0, proba) -> tuple[float, pd.DataFrame]:
    """Lowest under-triage among weights whose over-triage stays within OVERTRIAGE_LIMIT."""
    rows = [{"under_weight": w, **md.decision_metrics(y0, md.cost_sensitive_predict(proba, w))} for w in UNDER_WEIGHTS]
    sweep = pd.DataFrame(rows)
    ok = sweep[sweep.overtriage <= OVERTRIAGE_LIMIT]
    return float(ok.sort_values(["undertriage", "under_weight"]).iloc[0].under_weight), sweep


def main() -> None:
    warnings.filterwarnings("ignore")
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    _, X, y0, hospitals, dev = load()
    X_dev, y_dev, X_te, y_te = X[dev], y0[dev], X[~dev], y0[~dev]
    folds = hospital_folds(X_dev, y_dev, hospitals[dev])
    print(f"development {dev.sum():,} visits, {len(np.unique(hospitals[dev]))} hospital-years | "
          f"test {(~dev).sum():,} visits, {len(np.unique(hospitals[~dev]))} hospitals | {X.shape[1]} features")

    tuning, best, probas = [], {}, {}
    for name, spec in md.MODELS.items():
        for params in spec["grid"]:
            t = time.time()
            oof = oof_proba(lambda: md.build(name, params), X_dev, y_dev, folds)
            fold_loss = [md.probability_metrics(y_dev[te], oof[te])["log_loss"] for _, te in folds]
            row = {"model": name, "params": json.dumps(params), "cv_log_loss": float(np.mean(fold_loss)),
                   "cv_log_loss_sd": float(np.std(fold_loss, ddof=1))}
            tuning.append(row)
            print(f"  {name:22s} {row['params']:44s} CV log loss {row['cv_log_loss']:.4f} ({time.time() - t:.0f}s)")
            if name not in best or row["cv_log_loss"] < best[name]["cv_log_loss"]:
                best[name] = {**row, "params_dict": params}
                probas[f"oof__{name}"] = oof
        probas[f"test__{name}"] = md.build(name, best[name]["params_dict"]).fit(X_dev, y_dev).predict_proba(X_te)
    pd.DataFrame(tuning).to_csv(OUT / "tuning.csv", index=False)

    # Stacking: one more model that combines the four tuned ones. It is reported in the comparison; the model
    # that is deployed and analysed further is still the best single model, which the browser app can run.
    probas[f"oof__{md.STACK}"], probas[f"test__{md.STACK}"] = md.stack(
        [probas[f"oof__{m}"] for m in md.MODELS], y_dev, folds, [probas[f"test__{m}"] for m in md.MODELS])

    selected = min(best, key=lambda m: best[m]["cv_log_loss"])
    under_weight, sweep = choose_under_weight(y_dev, probas[f"oof__{selected}"])
    sweep.to_csv(OUT / "cost_weight_sweep.csv", index=False)

    # Comparison table: cross-validated (development) and 2022 test metrics for every model
    prior = np.bincount(y_dev, minlength=md.K) / len(y_dev)
    rows = [{"model": "Baseline (always Level 3)", "family": "-", "decision": "most likely level",
             **{f"test_{k}": v for k, v in {**md.probability_metrics(y_te, np.tile(prior, (len(y_te), 1))),
                                           **md.decision_metrics(y_te, np.full(len(y_te), prior.argmax()))}.items()}}]
    for name in [*md.MODELS, md.STACK]:
        oof, p_te = probas[f"oof__{name}"], probas[f"test__{name}"]
        rules = {"most likely level": lambda p: p.argmax(1)}
        if name == selected:
            rules[f"cost-sensitive (under-triage x{under_weight:g})"] = lambda p: md.cost_sensitive_predict(p, under_weight)
        for rule, decide in rules.items():
            rows.append({"model": name, "family": md.FAMILY.get(name, "stacking"), "decision": rule,
                         "best_params": best[name]["params"] if name in best else "logistic regression on the four models' log-probabilities",
                         **{f"cv_{k}": v for k, v in {**md.probability_metrics(y_dev, oof),
                                                     **md.decision_metrics(y_dev, decide(oof))}.items()},
                         **{f"test_{k}": v for k, v in {**md.probability_metrics(y_te, p_te),
                                                       **md.decision_metrics(y_te, decide(p_te))}.items()}})
    comparison = pd.DataFrame(rows)
    comparison.to_csv(OUT / "model_comparison.csv", index=False)

    np.savez_compressed(OUT / "probabilities.npz", **probas)
    (OUT / "selection.json").write_text(json.dumps({
        "selected_model": selected, "under_weight": under_weight,
        "best_params": {m: b["params_dict"] for m, b in best.items()},
        "n_development": int(dev.sum()), "n_test": int((~dev).sum()), "features": ft.FEATURES,
        "note": "Research prototype for decision support only; not for clinical use."}, indent=2))

    show = ["model", "family", "decision", "cv_log_loss", "test_log_loss", "test_macro_f1", "test_weighted_kappa",
            "test_undertriage", "test_overtriage", "test_recall_L1", "test_high_acuity_sensitivity"]
    print(f"\nSelected by cross-validated log loss: {selected} | under-triage weight {under_weight:g}")
    print(comparison[show].round(3).to_string(index=False))
    print(f"done in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
