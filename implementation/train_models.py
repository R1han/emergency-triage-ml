"""Steps 2-5: split, train and compare models, evaluate the best one once on the test set, explain it.

Run:  python train_models.py
Writes everything to ./outputs and the final model to ./models.
"""
from __future__ import annotations

import json
import time
import warnings
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (balanced_accuracy_score, classification_report, cohen_kappa_score,
                             confusion_matrix, f1_score, recall_score)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

import prepare_data as prep

warnings.filterwarnings("ignore")
SEED = 42
HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"; OUT.mkdir(exist_ok=True)
MODELS = HERE / "models"; MODELS.mkdir(exist_ok=True)


# ------------------------------------------------------------------ preprocessing
def preprocessor(scale: bool) -> ColumnTransformer:
    """Fitted on training folds only (it lives inside the Pipeline).

    Numbers: median fill + a 0/1 "was missing" column, so the model can learn from missingness.
    Categories: already contain explicit "blank", "unknown", "not_applicable" labels -> one-hot.
    Reason-for-visit codes seen fewer than 20 times are pooled into one "infrequent" column.
    """
    num_steps = [("fill", SimpleImputer(strategy="median", add_indicator=True))]
    if scale:
        num_steps.append(("scale", StandardScaler()))
    return ColumnTransformer([
        ("num", Pipeline(num_steps), prep.NUMERIC_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False),
         prep.CATEGORICAL_FEATURES),
    ])


# Class imbalance: every model weights classes inversely to their frequency.
MODELS_TO_TRY = {
    "Logistic Regression": dict(
        est=LogisticRegression(max_iter=4000, class_weight="balanced"), scale=True,
        grid={"model__C": [0.05, 0.3, 1.0]}),
    "Random Forest": dict(
        est=RandomForestClassifier(n_estimators=400, class_weight="balanced_subsample", n_jobs=-1, random_state=SEED),
        scale=False, grid={"model__max_depth": [12, None], "model__min_samples_leaf": [3, 8]}),
    "XGBoost": dict(
        est=XGBClassifier(n_estimators=400, subsample=0.8, colsample_bytree=0.7, tree_method="hist",
                          eval_metric="mlogloss", n_jobs=-1, random_state=SEED),
        scale=False, weights=True, grid={"model__max_depth": [3, 5], "model__learning_rate": [0.03, 0.08]}),
    "Neural Network (MLP)": dict(
        est=MLPClassifier(hidden_layer_sizes=(64, 32), early_stopping=True, max_iter=400, random_state=SEED),
        scale=True, weights=True, grid={"model__alpha": [1e-3, 1e-2]}),
}


# ------------------------------------------------------------------ metrics
def undertriage(y_true, y_pred) -> float:
    """Predicted LESS urgent than the nurse (higher level number): the dangerous error."""
    return float(np.mean(np.asarray(y_pred) > np.asarray(y_true)))


def overtriage(y_true, y_pred) -> float:
    return float(np.mean(np.asarray(y_pred) < np.asarray(y_true)))


def metrics(y_true, y_pred) -> dict:
    rec = recall_score(y_true, y_pred, labels=prep.LEVELS, average=None, zero_division=0)
    return {
        "accuracy": float(np.mean(np.asarray(y_true) == np.asarray(y_pred))),
        "macro_f1": f1_score(y_true, y_pred, average="macro"),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "weighted_kappa": cohen_kappa_score(y_true, y_pred, weights="quadratic"),
        "undertriage_rate": undertriage(y_true, y_pred),
        "overtriage_rate": overtriage(y_true, y_pred),
        **{f"recall_L{l}": float(r) for l, r in zip(prep.LEVELS, rec)},
    }


def plot_confusion(y_true, y_pred, title: str, path: Path) -> None:
    cm = confusion_matrix(y_true, y_pred, labels=prep.LEVELS)
    norm = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(5.6, 4.6))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            colour = "white" if norm[i, j] > 0.55 else ("#b23a1e" if j > i else "#1b2a32")
            ax.text(j, i, f"{cm[i, j]}\n{norm[i, j]:.0%}", ha="center", va="center", fontsize=8, color=colour)
    ticks = [f"{l}\n{prep.LEVEL_NAMES[l]}" for l in prep.LEVELS]
    ax.set_xticks(range(5), ticks, fontsize=7); ax.set_yticks(range(5), ticks, fontsize=7)
    ax.set_xlabel("predicted level"); ax.set_ylabel("nurse-assigned level")
    ax.set_title(title + "\n(red text above the diagonal = under-triage)", fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


# ------------------------------------------------------------------ main
def main() -> None:
    t0 = time.time()
    X, y, raw = prep.load_dataset()
    prep.missing_report(raw).to_csv(OUT / "missing_values_report.csv")
    print(f"labelled visits {len(X):,} | features {X.shape[1]}")

    # 80/20 split, stratified so every level appears in both parts. The test set is used once, at the end.
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    y_tr0, y_te0 = y_tr - 1, y_te - 1                       # models see classes 0..4
    w_tr = compute_sample_weight("balanced", y_tr0)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    print(f"train {len(X_tr):,} | test {len(X_te):,}")

    # Baseline: always predict the most common level (Urgent)
    base = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr0)
    rows = [{"model": "Baseline (always Level 3)", "cv_macro_f1": np.nan, "cv_sd": np.nan,
             "best_params": "-", **{f"test_{k}": v for k, v in metrics(y_te, base.predict(X_te) + 1).items()}}]

    fitted = {}
    for name, spec in MODELS_TO_TRY.items():
        t = time.time()
        pipe = Pipeline([("prep", preprocessor(spec["scale"])), ("model", clone(spec["est"]))])
        search = GridSearchCV(pipe, spec["grid"], scoring="f1_macro", cv=cv, n_jobs=-1, refit=True)
        fit_kw = {"model__sample_weight": w_tr} if spec.get("weights") else {}
        search.fit(X_tr, y_tr0, **fit_kw)
        i = search.best_index_
        pred = search.predict(X_te) + 1
        fitted[name] = search.best_estimator_
        rows.append({"model": name, "cv_macro_f1": search.cv_results_["mean_test_score"][i],
                     "cv_sd": search.cv_results_["std_test_score"][i],
                     "best_params": json.dumps({k.replace("model__", ""): v for k, v in search.best_params_.items()}),
                     **{f"test_{k}": v for k, v in metrics(y_te, pred).items()}})
        print(f"  {name:22s} CV macro-F1 {rows[-1]['cv_macro_f1']:.3f} +/- {rows[-1]['cv_sd']:.3f}  ({time.time()-t:.0f}s)")

    results = pd.DataFrame(rows)
    results.to_csv(OUT / "model_comparison.csv", index=False)

    # Choose the final model by cross-validation (never by the test score)
    best_name = results.dropna(subset=["cv_macro_f1"]).sort_values("cv_macro_f1", ascending=False).iloc[0]["model"]
    best = fitted[best_name]
    pred_te = best.predict(X_te) + 1
    best_metrics = metrics(y_te, pred_te)
    report = classification_report(y_te, pred_te, labels=prep.LEVELS,
                                   target_names=[f"{l} {prep.LEVEL_NAMES[l]}" for l in prep.LEVELS], digits=3)
    (OUT / "classification_report.txt").write_text(f"Final model: {best_name}\n\n{report}")
    plot_confusion(y_te, pred_te, f"{best_name}: test set ({len(y_te):,} visits)", OUT / "confusion_matrix.png")

    # Model comparison chart
    show = results.set_index("model")[["test_macro_f1", "test_weighted_kappa", "test_balanced_accuracy"]]
    ax = show.plot.barh(figsize=(7.5, 3.8), color=["#2a9d8f", "#3a7ca5", "#f4a261"], width=0.75)
    ax.set_xlabel("score on test set"); ax.set_title("Model comparison (test set)"); ax.invert_yaxis()
    ax.legend(["macro-F1", "weighted kappa", "balanced accuracy"], fontsize=8, loc="lower right")
    for c in ax.containers:
        ax.bar_label(c, fmt="%.2f", fontsize=7, padding=2)
    ax.set_xlim(0, max(0.8, show.max().max() + 0.1))
    plt.tight_layout(); plt.savefig(OUT / "model_comparison.png", dpi=150); plt.close()

    # Explain: permutation importance on the raw input columns (drop in macro-F1 when a column is shuffled)
    pi = permutation_importance(best, X_te, y_te0, scoring="f1_macro", n_repeats=10, random_state=SEED, n_jobs=-1)
    imp = pd.DataFrame({"importance": pi.importances_mean, "sd": pi.importances_std}, index=X_te.columns)
    imp = imp.sort_values("importance", ascending=False)
    imp.to_csv(OUT / "feature_importance.csv")
    top = imp.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 4.8))
    ax.barh(top.index, top["importance"], xerr=top["sd"], color="#3a7ca5")
    ax.set_xlabel("drop in macro-F1 when the feature is shuffled")
    ax.set_title(f"What drives the {best_name} prediction (top 15)")
    plt.tight_layout(); plt.savefig(OUT / "feature_importance.png", dpi=150); plt.close()

    joblib.dump(best, MODELS / "triage_model.joblib")
    meta = {"model": best_name, "features": prep.FEATURES, "n_train": len(X_tr), "n_test": len(X_te),
            "test_metrics": {k: round(float(v), 4) for k, v in best_metrics.items()},
            "note": "Research prototype for decision support only; not for clinical use."}
    (MODELS / "triage_model_meta.json").write_text(json.dumps(meta, indent=2))

    print(f"\nFinal model (chosen by CV): {best_name}")
    for k, v in best_metrics.items():
        print(f"  test {k:20s} {v:.3f}")
    print("\n" + report)
    print("top features:", ", ".join(imp.head(8).index))
    print(f"done in {time.time()-t0:.0f}s -> {OUT}")


if __name__ == "__main__":
    main()
