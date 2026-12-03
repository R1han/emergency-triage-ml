"""Ideas tested on development data, kept so each result can be reproduced. Two were adopted (the words of the
reason names, and recalibration on the latest two years); the rest were not.

  1 Children   age-relative inputs (infant age in days, vital signs relative to the age limit, infant fever)
               and a children-only model, against the single all-ages model
  2 Drift      recalibrating the risk on the latest training year before predicting the next year
  3 Over 65    blood-pressure-derived inputs, a third reason for visit, hospital region / metropolitan
               area / month, and a 65-and-over-only model, against the single all-ages model
  4 Words      the words of the reason-for-visit names as extra inputs (the survey has no free text): ADOPTED
  5 Tuning     slower learning with more trees, the best settings of a wider early-stopping search
  6 Imbalance  SMOTE and class weights for Task 1, against the cost-sensitive rule that is used

The drift check also tries weighting recent years more, training on the latest three years only, and
recalibrating on the latest two years.

Everything here is evaluated with hospitals held out; the 2022 test year enters only as the last
"next year" of the drift check.

Run (after triage.outcomes):  python -m triage.experiments
  -> outputs/analysis/experiment_paediatric.csv, experiment_recalibration.csv, experiment_over_65.csv,
     experiment_reason_words.csv, experiment_tuning.csv, experiment_imbalance.csv
"""
from __future__ import annotations

import json
import time
import warnings

import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.utils.class_weight import compute_sample_weight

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
    visits, X, level, hospitals, dev = train.load(labelled_only=False)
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
        variants = {"all-ages model (used)": saved[f"oof_as_trained__{o}"][child[dev]],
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
                held_out, p = saved[f"oof_as_trained__{o}"], saved[f"test_as_trained__{o}"]
            else:
                held_out = oof(model(o), X[tr], y[tr], hospitals[tr])
                p = model(o)().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
            def recalibrated(years_back: int) -> np.ndarray:
                recent = year[tr] >= target - years_back
                slope, intercept = md.calibration_slope_intercept(y[tr][recent], held_out[recent])
                return 1 / (1 + np.exp(-(intercept + slope * logit(p))))

            def refit(mask, weight=None) -> np.ndarray:
                kw = {} if weight is None else {"model__sample_weight": weight}
                return model(o)().fit(X[mask], y[mask], **kw).predict_proba(X[te])[:, 1]

            variants = {"as trained": p,
                        "recalibrated on the latest training year": recalibrated(1),
                        "recalibrated on the latest two training years (used)": recalibrated(2),
                        "recent years weighted more (weight halves every two years)": refit(tr, 0.5 ** ((target - 1 - year[tr]) / 2.0)),
                        "trained on the latest three years only": refit(tr & (year >= target - 3))}
            for label, q in variants.items():
                rows.append({"outcome": o, "predicted year": target, "risk": label, "AUC": roc_auc_score(y[te], q),
                             "observed/expected": y[te].mean() / q.mean(),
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
        variants = {"all-ages model (used)": saved[f"oof_as_trained__{o}"][old[dev]],
                    "+ mean arterial pressure, pulse pressure, third reason": oof(model(o, **haemo), Xh[dev], y[dev], hospitals[dev])[old[dev]],
                    "+ those and region, metropolitan area, month": oof(model(o, **context), Xc[dev], y[dev], hospitals[dev])[old[dev]],
                    "65-and-over-only model": oof(model(o), X[elders], y[elders], hospitals[elders])}
        for label, p in variants.items():
            rows.append({"outcome": o, "model": label, "patients 65+": int(elders.sum()), "events": int(y[elders].sum()),
                         "AUC": roc_auc_score(y[elders], p), "average precision": average_precision_score(y[elders], p),
                         "observed/expected": y[elders].mean() / p.mean(), "log_loss": md.log_loss(y[elders], p)})
        for lo, hi in [(65, 74), (75, 84), (85, 200)]:            # ranking gets harder with age
            band = old[dev] & (visits.AGE.to_numpy()[dev] >= lo) & (visits.AGE.to_numpy()[dev] <= hi)
            p = saved[f"oof_as_trained__{o}"][band]
            rows.append({"outcome": o, "model": f"all-ages model, age {lo}-{hi}" if hi < 200 else "all-ages model, age 85 and over",
                         "patients 65+": int(band.sum()), "events": int(y[dev][band].sum()), "AUC": roc_auc_score(y[dev][band], p),
                         "average precision": average_precision_score(y[dev][band], p),
                         "observed/expected": y[dev][band].mean() / p.mean(), "log_loss": md.log_loss(y[dev][band], p)})
    elderly = pd.DataFrame(rows).round(4)
    elderly.to_csv(OUT / "experiment_over_65.csv", index=False)
    print(elderly.to_string(index=False))

    # ---------------- 4 words of the reason-for-visit names (adopted)
    # The survey has no free text. The nearest thing: the words in the names of the first three reasons, so that
    # rare complaints (pooled into one "infrequent" category) can share what they have in common with frequent ones.
    # This one helped and is part of the pipeline; the comparison here is against the same models without the words.
    rows = []
    for o in outcomes.OUTCOMES:
        y = outcome[o].to_numpy()[dev]
        for label, p in [("with reason-name words (used)", saved[f"oof_as_trained__{o}"]),
                         ("without the words", oof(model(o, text=[]), X[dev], y, hospitals[dev]))]:
            rows.append({"task": o, "inputs": label, "AUC": roc_auc_score(y, p), "average precision": average_precision_score(y, p),
                         "log_loss": md.log_loss(y, p)})
    chosen = json.loads((train.OUT / "selection.json").read_text())
    triage_model, has_level = chosen["selected_model"], dev & (level >= 0)
    y, folds = level[has_level], train.hospital_folds(X[has_level], level[has_level], hospitals[has_level])
    without = train.oof_proba(lambda: md.build(triage_model, chosen["best_params"][triage_model], text=[]), X[has_level], y, folds)
    for label, p in [("with reason-name words (used)", np.load(train.OUT / "probabilities.npz")[f"oof__{triage_model}"]),
                     ("without the words", without)]:
        rows.append({"task": "triage level", "inputs": label, "AUC": roc_auc_score(y <= 1, p[:, :2].sum(1)),
                     "weighted_kappa": md.decision_metrics(y, p.argmax(1))["weighted_kappa"], "log_loss": md.log_loss(y, p)})
    reason_words = pd.DataFrame(rows).round(4)
    reason_words.to_csv(OUT / "experiment_reason_words.csv", index=False)
    print(reason_words.to_string(index=False))

    # ---------------- 5 wider tuning
    # An early-stopping search over depth 3-6, learning rate 0.03-0.1 and minimum leaf weight 1-5 pointed to slower
    # learning with more trees. Its best settings are compared here with the settings in use, with hospitals held out.
    candidates = [dict(max_depth=4, learning_rate=0.03, n_estimators=800), dict(max_depth=3, learning_rate=0.03, n_estimators=1200),
                  dict(max_depth=6, learning_rate=0.03, n_estimators=600, min_child_weight=5)]
    rows = []
    for o in outcomes.OUTCOMES:
        y = outcome[o].to_numpy()[dev]
        rows.append({"outcome": o, "settings": json.dumps(params[o]) + " (used)", "AUC": roc_auc_score(y, saved[f"oof_as_trained__{o}"]),
                     "log_loss": md.log_loss(y, saved[f"oof_as_trained__{o}"])})
        for candidate in candidates:
            p = oof(lambda: md.build(outcomes.MODEL, candidate), X[dev], y, hospitals[dev])
            rows.append({"outcome": o, "settings": json.dumps(candidate), "AUC": roc_auc_score(y, p), "log_loss": md.log_loss(y, p)})
    tuning = pd.DataFrame(rows).round(4)
    tuning.to_csv(OUT / "experiment_tuning.csv", index=False)
    print(tuning.to_string(index=False))

    # ---------------- 6 class imbalance: SMOTE and class weights against the cost-sensitive rule (Task 1)
    # Level 1 is about 1% of visits. Three ways to respond: synthetic minority oversampling (SMOTE), class weights,
    # or leaving the data alone and applying the cost of under-triage when the level is chosen (used).
    # SMOTE is applied to training folds only, never to the held-out fold. Dense matrices for all variants.
    weight, settings = chosen["under_weight"], chosen["best_params"][triage_model]
    Xl, y = X[has_level], level[has_level]             # the triage level again (the tuning section reused y for outcomes)

    def held_out(how: str) -> np.ndarray:
        p = np.zeros((len(y), md.K))
        for tr, te in folds:
            pipe = md.build(triage_model, settings)
            A, target, kw = pipe[0].fit_transform(Xl.iloc[tr]).toarray(), y[tr], {}
            if how == "smote":
                A, target = SMOTE(random_state=md.SEED).fit_resample(A, target)
            if how == "weights":
                kw = {"sample_weight": compute_sample_weight("balanced", target)}
            p[te] = pipe[-1].fit(A, target, **kw).predict_proba(pipe[0].transform(Xl.iloc[te]).toarray())
        return p

    plain = held_out("none")
    variants = [("no rebalancing, most likely level", plain, plain.argmax(1)),
                (f"no rebalancing + cost-sensitive rule x{weight:g} (used)", plain, md.cost_sensitive_predict(plain, weight))]
    for label, how in [("class weights, most likely level", "weights"), ("SMOTE, most likely level", "smote")]:
        p = held_out(how)
        variants.append((label, p, p.argmax(1)))
    keep = ["weighted_kappa", "macro_f1", "recall_L1", "high_acuity_sensitivity", "undertriage", "overtriage"]
    imbalance = pd.DataFrame([{"approach": label, **{k: md.probability_metrics(y, p)[k] for k in ("log_loss", "ece")},
                               **{k: md.decision_metrics(y, level_)[k] for k in keep}} for label, p, level_ in variants]).round(4)
    imbalance.to_csv(OUT / "experiment_imbalance.csv", index=False)
    print(imbalance.to_string(index=False))
    print(f"done in {time.time() - t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
