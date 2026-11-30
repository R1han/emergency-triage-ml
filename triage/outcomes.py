"""Outcome models: risk of a critical outcome and of hospital admission, from arrival information.

Unlike the triage-level model these need no nurse label, so they are trained on ALL development
visits (2015-2021), including the ~31% without a recorded triage level, and tested on all 2022 visits.

Run (after triage.train):  python -m triage.outcomes
  -> outputs/outcome_tuning.csv, outcome_probabilities.npz, outcome_selection.json

Saved risks (one array per outcome; rows follow train.load(labelled_only=False)):
  oof                development visits, each predicted with its hospital held out
  test               2022 visits, model fitted on all development visits
  oof_as_trained / test_as_trained   the same two before recalibration on the latest two development years
  test_no_history    same, without the medical-history features
  test_labelled_only same, fitted only on visits that have a triage level
  oof_with_nurse / test_with_nurse   arrival data + the nurse's level (visits with a level only)
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd

from . import data, features as ft, modeling as md, train

OUTCOMES = ["critical", "admitted"]
MODEL = "XGBoost"
RECENT_YEARS = 2            # recalibrate on the last two development years (see triage/experiments.py, drift)


def risk(model: str, params: dict, X_fit, y_fit, X_new, **kw) -> np.ndarray:
    return md.build(model, params, **kw).fit(X_fit, y_fit).predict_proba(X_new)[:, 1]


def main() -> None:
    warnings.filterwarnings("ignore")
    t0 = time.time()
    visits, X, level, hospitals, dev = train.load(labelled_only=False)
    has_level = level >= 0
    outcome = ft.outcomes(visits)
    X_dev, X_te = X[dev], X[~dev]
    folds = train.hospital_folds(X_dev, outcome["admitted"].to_numpy()[dev], hospitals[dev])
    no_history = dict(numeric=[c for c in ft.NUMERIC_FEATURES if c not in ft.GROUPS["medical history"]])
    with_nurse = dict(numeric=[*ft.NUMERIC_FEATURES, "NURSE_LEVEL"])
    X_nurse = X.assign(NURSE_LEVEL=level + 1.0)
    print(f"development {dev.sum():,} visits ({(dev & has_level).sum():,} with a triage level) | test {(~dev).sum():,} visits")

    # Outcome rates drift (critical outcomes rose from 2020), so the size of each risk is re-fitted on the most recent
    # development years, using risks predicted with the visit's hospital held out. The ranking is untouched.
    recent = visits["YEAR"].to_numpy() >= data.TEST_YEAR - RECENT_YEARS
    tuning, saved, selection, calibration = [], {}, {}, {}
    for o in OUTCOMES:
        y = outcome[o].to_numpy()
        candidates = [("Logistic Regression", {"C": 0.1})] + [(MODEL, p) for p in md.MODELS[MODEL]["grid"]]
        best = None
        for model, params in candidates:
            t = time.time()
            oof = train.oof_proba(lambda: md.build(model, params), X_dev, y[dev], folds)[:, 1]
            loss = [md.log_loss(y[dev][te], oof[te]) for _, te in folds]
            row = {"outcome": o, "model": model, "params": json.dumps(params), "cv_log_loss": float(np.mean(loss)),
                   "cv_log_loss_sd": float(np.std(loss, ddof=1))}
            tuning.append(row)
            print(f"  {o:9s} {model:20s} {row['params']:44s} CV log loss {row['cv_log_loss']:.4f} ({time.time() - t:.0f}s)")
            if model == MODEL and (best is None or row["cv_log_loss"] < best[0]):       # the linear model is a reference only
                best = (row["cv_log_loss"], params, oof)
        _, params, oof = best
        selection[o] = params
        test = risk(MODEL, params, X_dev, y[dev], X_te)
        saved[f"oof_as_trained__{o}"], saved[f"test_as_trained__{o}"] = oof, test
        calibration[o] = md.calibration_slope_intercept(y[dev][recent[dev]], oof[recent[dev]])
        saved[f"oof__{o}"], saved[f"test__{o}"] = md.recalibrate(oof, *calibration[o]), md.recalibrate(test, *calibration[o])
        saved[f"test_no_history__{o}"] = risk(MODEL, params, X_dev, y[dev], X_te, **no_history)
        m = dev & has_level
        saved[f"test_labelled_only__{o}"] = risk(MODEL, params, X[m], y[m], X_te)
        # with the nurse's level as an extra input: only visits that have one
        Xn, yn, hn = X_nurse[m], y[m], hospitals[m]
        oof = train.oof_proba(lambda: md.build(MODEL, params, **with_nurse), Xn, yn, train.hospital_folds(Xn, yn, hn))[:, 1]
        test = risk(MODEL, params, Xn, yn, X_nurse[~dev & has_level], **with_nurse)
        calibration[f"{o}_with_nurse"] = md.calibration_slope_intercept(yn[recent[m]], oof[recent[m]])
        saved[f"oof_with_nurse__{o}"] = md.recalibrate(oof, *calibration[f"{o}_with_nurse"])
        saved[f"test_with_nurse__{o}"] = md.recalibrate(test, *calibration[f"{o}_with_nurse"])

    pd.DataFrame(tuning).to_csv(train.OUT / "outcome_tuning.csv", index=False)
    np.savez_compressed(train.OUT / "outcome_probabilities.npz", **saved)
    (train.OUT / "outcome_selection.json").write_text(json.dumps(
        {"model": MODEL, "best_params": selection, "recalibrated_on_years": RECENT_YEARS,
         "calibration": {k: {"slope": s, "intercept": i} for k, (s, i) in calibration.items()}}, indent=2))
    print(f"selected: {selection}\ncalibration: {calibration}\ndone in {time.time() - t0:.0f}s -> {train.OUT}")


if __name__ == "__main__":
    main()
