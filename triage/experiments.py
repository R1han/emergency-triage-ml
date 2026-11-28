"""Two ideas that were tested on development data and NOT adopted, kept so the result can be reproduced.

  1 Children   age-relative inputs (infant age in days, vital signs relative to the age limit, infant fever)
               and a children-only model, against the single all-ages model
  2 Drift      recalibrating the risk on the latest training year before predicting the next year
  3 Over 65    blood-pressure-derived inputs, a third reason for visit, hospital region / metropolitan
               area / month, and a 65-and-over-only model, against the single all-ages model

Everything here is evaluated with hospitals held out; the 2022 test year enters only as the last
"next year" of the drift check.

Run (after triage.outcomes):  python -m triage.experiments
  -> outputs/analysis/experiment_paediatric.csv, experiment_recalibration.csv, experiment_over_65.csv
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from . import features as ft, modeling as md, outcomes, train
from .analysis import OUT

logit = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))


def age_relative(visits: pd.DataFrame, X: pd.DataFrame) -> pd.DataFrame:
    days = pd.to_numeric(visits["AGEDAYS"], errors="coerce")
    infant = (X.AGE == 0) & days.between(0, 90)
    bands = [infant, X.AGE < 3, X.AGE < 8]
    return X.assign(AGE_FINE=np.where((X.AGE == 0) & days.between(0, 365), days / 365.0, X.AGE),
                    HR_RATIO=X.PULSE / np.select(bands, [180, 160, 140], 100),
                    RR_RATIO=X.RESPR / np.select(bands, [50, 40, 30], 20),
                    FEVER_INFANT=((X.TEMPF >= 100.4) & infant).astype(float).where(X.TEMPF.notna()))


def main() -> None:
    warnings.filterwarnings("ignore")
    t0 = time.time()
    visits, X, _, hospitals, dev = train.load(labelled_only=False)
    outcome = ft.outcomes(visits)
    params = json.loads((train.OUT / "outcome_selection.json").read_text())["best_params"]
    saved = np.load(train.OUT / "outcome_probabilities.npz")
    year, child = visits.YEAR.to_numpy(), (visits.AGE < 18).to_numpy()
    model = lambda o, **kw: (lambda: md.build(outcomes.MODEL, params[o], **kw))
    oof = lambda make, Xa, ya, ha: train.oof_proba(make, Xa, ya, train.hospital_folds(Xa, ya, ha))[:, 1]

    # ---------------- 1 children
    Xr = age_relative(visits, X)
    extra = dict(numeric=[*ft.NUMERIC_FEATURES, "AGE_FINE", "HR_RATIO", "RR_RATIO", "FEVER_INFANT"])
    rows = []
    for o in outcomes.OUTCOMES:
        y, kids = outcome[o].to_numpy(), dev & child
        variants = {"all-ages model (used)": saved[f"oof__{o}"][child[dev]],
                    "all-ages model + age-relative inputs": oof(model(o, **extra), Xr[dev], y[dev], hospitals[dev])[child[dev]],
                    "children-only model": oof(model(o), X[kids], y[kids], hospitals[kids]),
                    "children-only model + age-relative inputs": oof(model(o, **extra), Xr[kids], y[kids], hospitals[kids])}
        for label, p in variants.items():
            rows.append({"outcome": o, "model": label, "children": int(kids.sum()), "events": int(y[kids].sum()),
                         "AUC": roc_auc_score(y[kids], p), "average precision": average_precision_score(y[kids], p),
                         "observed/expected": y[kids].mean() / p.mean(), "log_loss": md.log_loss(y[kids], p)})
    paediatric = pd.DataFrame(rows).round(4)
    paediatric.to_csv(OUT / "experiment_paediatric.csv", index=False)
    print(paediatric.to_string(index=False))

    # ---------------- 2 drift
    rows = []
    for o in outcomes.OUTCOMES:
        y = outcome[o].to_numpy()
        for target in [2019, 2020, 2021, 2022]:
            tr, te = year < target, year == target
            if target == 2022:                                   # already computed by triage.outcomes
                held_out, p = saved[f"oof__{o}"], saved[f"test__{o}"]
            else:
                held_out = oof(model(o), X[tr], y[tr], hospitals[tr])
                p = model(o)().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
            latest = year[tr] == target - 1
            slope, intercept = md.calibration_slope_intercept(y[tr][latest], held_out[latest])
            recalibrated = 1 / (1 + np.exp(-(intercept + slope * logit(p))))
            for label, q in [("as trained (used)", p), ("recalibrated on the latest training year", recalibrated)]:
                rows.append({"outcome": o, "predicted year": target, "risk": label, "observed/expected": y[te].mean() / q.mean(),
                             "calibration slope": md.calibration_slope_intercept(y[te], q)[0],
                             "Brier score": np.mean((q - y[te]) ** 2), "log_loss": md.log_loss(y[te], q)})
    drift = pd.DataFrame(rows).round(4)
    drift.to_csv(OUT / "experiment_recalibration.csv", index=False)
    print(drift.to_string(index=False))

    # ---------------- 3 patients 65 and over
    old = (visits.AGE >= 65).to_numpy()
    Xh = X.assign(MAP=(X.BPSYS + 2 * X.BPDIAS) / 3, PULSE_PRESSURE=X.BPSYS - X.BPDIAS, RFV3_3D=ft._rfv_3d(visits["RFV3"]))
    Xc = Xh.assign(**{c: ft._category(visits[c]) for c in ["REGION", "MSA", "VMONTH"]})
    haemo = dict(numeric=[*ft.NUMERIC_FEATURES, "MAP", "PULSE_PRESSURE"], categorical=[*ft.CATEGORICAL_FEATURES, "RFV3_3D"])
    context = dict(numeric=haemo["numeric"], categorical=[*haemo["categorical"], "REGION", "MSA", "VMONTH"])
    rows = []
    for o in outcomes.OUTCOMES:
        y, elders = outcome[o].to_numpy(), dev & old
        variants = {"all-ages model (used)": saved[f"oof__{o}"][old[dev]],
                    "+ mean arterial pressure, pulse pressure, third reason": oof(model(o, **haemo), Xh[dev], y[dev], hospitals[dev])[old[dev]],
                    "+ those and region, metropolitan area, month": oof(model(o, **context), Xc[dev], y[dev], hospitals[dev])[old[dev]],
                    "65-and-over-only model": oof(model(o), X[elders], y[elders], hospitals[elders])}
        for label, p in variants.items():
            rows.append({"outcome": o, "model": label, "patients 65+": int(elders.sum()), "events": int(y[elders].sum()),
                         "AUC": roc_auc_score(y[elders], p), "average precision": average_precision_score(y[elders], p),
                         "observed/expected": y[elders].mean() / p.mean(), "log_loss": md.log_loss(y[elders], p)})
        for lo, hi in [(65, 74), (75, 84), (85, 200)]:            # ranking gets harder with age
            band = old[dev] & (visits.AGE.to_numpy()[dev] >= lo) & (visits.AGE.to_numpy()[dev] <= hi)
            p = saved[f"oof__{o}"][band]
            rows.append({"outcome": o, "model": f"all-ages model, age {lo}-{hi}" if hi < 200 else "all-ages model, age 85 and over",
                         "patients 65+": int(band.sum()), "events": int(y[dev][band].sum()), "AUC": roc_auc_score(y[dev][band], p),
                         "average precision": average_precision_score(y[dev][band], p),
                         "observed/expected": y[dev][band].mean() / p.mean(), "log_loss": md.log_loss(y[dev][band], p)})
    elderly = pd.DataFrame(rows).round(4)
    elderly.to_csv(OUT / "experiment_over_65.csv", index=False)
    print(elderly.to_string(index=False))
    print(f"done in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
