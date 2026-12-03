"""Models, metrics, decision rules and resampling statistics shared by train.py and analysis.py."""
from __future__ import annotations

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score, f1_score, log_loss
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from scipy import sparse
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from . import features as ft

SEED = 42
K = len(ft.LEVELS)


def make_pipeline(estimator, scale: bool, numeric=None, categorical=None, text=None) -> Pipeline:
    """Preprocessing lives inside the pipeline, so it is always fitted on training folds only.

    Numbers: median fill + a 0/1 "was missing" column. Categories: one-hot; codes seen fewer than
    50 times are pooled into one "infrequent" column (also used for codes never seen in training).
    """
    numeric = ft.NUMERIC_FEATURES if numeric is None else numeric
    categorical = ft.CATEGORICAL_FEATURES if categorical is None else categorical
    num_steps = [("fill", SimpleImputer(strategy="median", add_indicator=True))]
    # Linear and neural models get a dense, scaled matrix. Tree models get a sparse one, about 2.5x faster to fit.
    # XGBoost reads the EMPTY cells of a sparse matrix as "missing", so the numeric block stores every cell,
    # zeros included (age 0 and pain 0 stay real values). Only the one-hot block is truly sparse; there an empty
    # cell means "not this category", which a tree handles identically whether it reads it as 0 or as missing.
    num_steps.append(("scale", StandardScaler()) if scale else ("pack", FunctionTransformer(_all_cells_stored, feature_names_out="one-to-one")))
    # Text: one 0/1 column per word that occurs in at least 0.2% of training visits (learned on training folds only).
    words = [("txt", CountVectorizer(binary=True, min_df=0.002, stop_words="english", token_pattern=r"[A-Za-z]{3,}", dtype=np.float32), col)
             for col in (ft.TEXT_FEATURES if text is None else text)]
    prep = ColumnTransformer([
        ("num", Pipeline(num_steps), numeric),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50, sparse_output=not scale), categorical),
        *words,
    ], sparse_threshold=0 if scale else 1)
    return Pipeline([("prep", prep), ("model", estimator)])


def _all_cells_stored(a: np.ndarray) -> sparse.csr_matrix:
    """Dense array -> CSR matrix that stores every cell explicitly, zeros included."""
    n, p = a.shape
    return sparse.csr_matrix((np.asarray(a, np.float32).ravel(), np.tile(np.arange(p), n), np.arange(0, n * p + 1, p)), shape=(n, p))


# No class weights: models are trained to give honest probabilities. Class imbalance and the
# asymmetric cost of under-triage are handled afterwards by the decision rule (cost_sensitive_predict).
MODELS = {
    "Logistic Regression": dict(
        est=LogisticRegression(max_iter=1000), scale=True, grid=[{"C": 0.1}, {"C": 1.0}]),
    "Random Forest": dict(
        est=RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED), scale=False,
        grid=[{"min_samples_leaf": 5}, {"min_samples_leaf": 20}]),
    "XGBoost": dict(
        est=XGBClassifier(n_estimators=400, subsample=0.8, colsample_bytree=0.7, tree_method="hist",
                          n_jobs=-1, random_state=SEED), scale=False,
        grid=[{"max_depth": 4, "learning_rate": 0.05}, {"max_depth": 4, "learning_rate": 0.1},
              {"max_depth": 6, "learning_rate": 0.05}, {"max_depth": 6, "learning_rate": 0.1}]),
    "Neural Network (MLP)": dict(
        est=MLPClassifier(hidden_layer_sizes=(64, 32), early_stopping=True, max_iter=200, random_state=SEED),
        scale=True, grid=[{"alpha": 1e-4}, {"alpha": 1e-2}]),
}


def build(model: str, params: dict | None = None, numeric=None, categorical=None, text=None) -> Pipeline:
    spec = MODELS[model]
    est = spec["est"].__class__(**{**spec["est"].get_params(), **(params or {})})
    return make_pipeline(est, spec["scale"], numeric, categorical, text)


FAMILY = {"Logistic Regression": "linear", "Random Forest": "bagging", "XGBoost": "boosting", "Neural Network (MLP)": "neural network"}
STACK = "Stacking (all four models)"


def stack(oof_by_model: list, y, folds, test_by_model: list) -> tuple[np.ndarray, np.ndarray]:
    """Stacking: a logistic regression learns how to combine the base models' probabilities.

    It is trained on out-of-fold probabilities, so it never sees a base model's prediction for a visit that
    model was trained on. Its own cross-validated probabilities use the same hospital folds. Returns
    (out-of-fold probabilities on development data, probabilities on the test set)."""
    logs = lambda parts: np.hstack([np.log(np.clip(p, 1e-6, 1)) for p in parts])
    Z, Z_test, y = logs(oof_by_model), logs(test_by_model), np.asarray(y)
    oof = np.zeros((len(y), K))
    for tr, te in folds:
        oof[te] = LogisticRegression(max_iter=1000).fit(Z[tr], y[tr]).predict_proba(Z[te])
    return oof, LogisticRegression(max_iter=1000).fit(Z, y).predict_proba(Z_test)


# ------------------------------------------------------------------ decision rules
def cost_matrix(under_weight: float) -> np.ndarray:
    """cost[true, pred] = distance in levels; under-triage (pred less urgent than true) costs `under_weight` x more."""
    t, p = np.meshgrid(np.arange(K), np.arange(K), indexing="ij")
    return np.where(p > t, under_weight * (p - t), t - p).astype(float)


def cost_sensitive_predict(proba: np.ndarray, under_weight: float) -> np.ndarray:
    """Bayes decision: the level (0..4) with the lowest expected cost under the model's probabilities."""
    return (proba @ cost_matrix(under_weight)).argmin(axis=1)


# ------------------------------------------------------------------ metrics (labels are 0..4)
def ranked_probability_score(y0: np.ndarray, proba: np.ndarray) -> float:
    """Proper scoring rule for ordered classes (0 = perfect). Penalises probability placed far from the truth."""
    cum_p = np.cumsum(proba, axis=1)[:, :-1]
    cum_y = (np.arange(K - 1)[None, :] >= np.asarray(y0)[:, None]).astype(float)
    return float(np.mean(np.sum((cum_p - cum_y) ** 2, axis=1) / (K - 1)))


def expected_calibration_error(y0: np.ndarray, proba: np.ndarray, bins: int = 10) -> float:
    """Gap between confidence and accuracy of the most likely level, averaged over confidence bins."""
    conf, pred = proba.max(1), proba.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            total += m.mean() * abs(np.mean(pred[m] == np.asarray(y0)[m]) - conf[m].mean())
    return float(total)


def decision_metrics(y0, pred, weight=None) -> dict:
    """Metrics of a chosen level. Under-triage = predicted less urgent than the nurse's level."""
    y0, pred = np.asarray(y0), np.asarray(pred)
    w = np.ones(len(y0)) if weight is None else np.asarray(weight, float)
    avg = lambda mask_values, m=None: float(np.average(mask_values if m is None else mask_values[m],
                                                       weights=w if m is None else w[m]))
    out = {
        "accuracy": avg(pred == y0),
        "macro_f1": float(f1_score(y0, pred, average="macro", labels=list(range(K)), sample_weight=w, zero_division=0)),
        "weighted_kappa": float(cohen_kappa_score(y0, pred, weights="quadratic", labels=list(range(K)), sample_weight=w)),
        "undertriage": avg(pred > y0),
        "overtriage": avg(pred < y0),
    }
    for k in range(K):
        m = y0 == k
        out[f"recall_L{k + 1}"] = avg(pred == k, m) if m.any() else np.nan
    high = y0 <= 1
    out["high_acuity_sensitivity"] = avg(pred <= 1, high) if high.any() else np.nan   # L1-2 kept as L1-2
    return out


def probability_metrics(y0, proba) -> dict:
    return {"log_loss": float(log_loss(y0, proba, labels=list(range(K)))),
            "rps": ranked_probability_score(y0, proba),
            "ece": expected_calibration_error(y0, proba)}


# ------------------------------------------------------------------ risk-model metrics (binary outcome)
def calibration_slope_intercept(y, p) -> tuple[float, float]:
    """Logistic recalibration of the outcome on logit(p). Perfect calibration: slope 1, intercept 0.
    Slope below 1 means the risks are too extreme; intercept above 0 means they are too low overall."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    fit = LogisticRegression(C=1e6, max_iter=1000).fit(np.log(p / (1 - p)).reshape(-1, 1), y)
    return float(fit.coef_[0, 0]), float(fit.intercept_[0])


def recalibrate(p, slope: float, intercept: float) -> np.ndarray:
    """Apply a logistic recalibration (from calibration_slope_intercept) to risks. The ranking does not change."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-(intercept + slope * np.log(p / (1 - p)))))


def net_benefit(y, flagged, threshold: float) -> float:
    """Decision-curve net benefit of acting on `flagged` patients when a risk of `threshold` justifies acting:
    true positives minus false positives weighted by threshold / (1 - threshold), per patient."""
    y, flagged = np.asarray(y, bool), np.asarray(flagged, bool)
    return float(((flagged & y).sum() - (flagged & ~y).sum() * threshold / (1 - threshold)) / len(y))


def alert_metrics(y, risk, cutoff: float) -> list[float]:
    """An alert fires when risk >= cutoff. Returns [alert rate, sensitivity, positive predictive value]."""
    y, fired = np.asarray(y, bool), np.asarray(risk) >= cutoff
    return [float(fired.mean()), float(fired[y].mean()) if y.any() else np.nan,
            float(y[fired].mean()) if fired.any() else np.nan]


# ------------------------------------------------------------------ statistics
def cluster_bootstrap(fn, groups, *arrays, n: int = 1000, seed: int = SEED):
    """Point estimate and percentile 95% CI, resampling whole hospitals with replacement.

    Visits from one hospital are correlated (same nurses, same triage habits), so resampling
    single visits would give intervals that are too narrow. `fn` may return one number or a
    list of numbers; estimate, low and high come back as arrays of that shape.
    """
    groups = np.asarray(groups)
    rng = np.random.default_rng(seed)
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    estimate = np.asarray(fn(*arrays), float)
    values = []
    for _ in range(n):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
        try:
            values.append(np.asarray(fn(*(a[idx] for a in arrays)), float))
        except ValueError:                                        # e.g. a resample with one outcome class only
            continue
    lo, hi = np.nanpercentile(np.array(values), [2.5, 97.5], axis=0)
    return estimate, lo, hi


def survey_bootstrap(fn, strata, psu, weight, *arrays, n: int = 1000, seed: int = SEED):
    """National estimate and 95% CI that respect the survey design.

    NHAMCS samples areas (primary sampling units) within strata, and each visit stands for `weight` visits
    nationally. Each replicate redraws the sampling units inside every stratum; `fn(*arrays, weight)` must
    use the weights. Returns estimate, low, high as arrays, like cluster_bootstrap."""
    strata, psu, weight = np.asarray(strata), np.asarray(psu), np.asarray(weight, float)
    rng = np.random.default_rng(seed)
    units = [[np.flatnonzero((strata == s) & (psu == u)) for u in np.unique(psu[strata == s])] for s in np.unique(strata)]
    estimate = np.asarray(fn(*arrays, weight), float)
    values = []
    for _ in range(n):
        idx = np.concatenate([members[i] for members in units for i in rng.integers(0, len(members), len(members))])
        try:
            values.append(np.asarray(fn(*(a[idx] for a in arrays), weight[idx]), float))
        except ValueError:
            continue
    lo, hi = np.nanpercentile(np.array(values), [2.5, 97.5], axis=0)
    return estimate, lo, hi


def conformal_thresholds(cal_proba: np.ndarray, cal_y0: np.ndarray, alpha: float) -> np.ndarray:
    """Class-conditional split conformal thresholds for the score 1 - p(true level)."""
    q = np.zeros(K)
    for k in range(K):
        s = np.sort(1 - cal_proba[cal_y0 == k, k])
        q[k] = s[min(int(np.ceil((len(s) + 1) * (1 - alpha))) - 1, len(s) - 1)]
    return q


def conformal_sets(proba: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Boolean [n, K]: level k is in the prediction set."""
    return (1 - proba) <= q
