"""Export the selected models as plain JSON so the browser UI (ui/) can run them without Python.

Run (after triage.analysis):  python -m triage.export_ui
  -> ui/model.json (models, preprocessing, labels, results)
     ui/parity.json (2022 visits with the probabilities Python gives)
Check:  node tests/ui_parity.js        -> the browser code must reproduce those probabilities

The exported models are fitted on the development years only (2015-2021), so the 2022 test
results in outputs/ describe exactly the models the UI runs.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from . import data, features as ft, modeling as md, outcomes, train

UI = data.ROOT / "ui"
CODEBOOK = data.ROOT / "docs" / "nhamcs_2022_documentation.pdf"
RFV_LABELS = UI / "rfv_labels.json"
N_PARITY = 200


def export_trees(model, with_means: bool = False) -> dict:
    """Flatten an XGBoost model into arrays. Node i: f[i] = feature index (-1 = leaf),
    t[i] = split threshold (leaf: its value), l[i] = index of the 'value < threshold' child;
    the other child is always l[i] + 1. With `with_means`, v[i] = average leaf value of the
    training visits that pass through node i, which the UI uses to say which inputs moved a risk."""
    nodes = model.get_booster().trees_to_dataframe()
    f, t, left, default, roots, mean = [], [], [], [], [], []
    for tree_id, g in nodes.groupby("Tree", sort=True):
        by_id = g.set_index("ID").to_dict("index")
        order = [f"{tree_id}-0"]
        for node_id in order:                                    # breadth-first; the list grows while we walk it
            if by_id[node_id]["Feature"] != "Leaf":
                order += [by_id[node_id]["Yes"], by_id[node_id]["No"]]
        position = {node_id: len(f) + i for i, node_id in enumerate(order)}
        roots.append(len(f))
        for node_id in order:
            node = by_id[node_id]
            if node["Feature"] == "Leaf":
                f.append(-1); t.append(float(f"{node['Gain']:.6g}")); left.append(0); default.append(0)
            else:
                f.append(int(node["Feature"][1:])); t.append(float(str(np.float32(node["Split"])))); left.append(position[node["Yes"]])
                default.append(0 if node["Missing"] == node["Yes"] else 1)
        if with_means:
            value = {}
            for node_id in reversed(order):                      # children come after parents, so walk backwards
                node = by_id[node_id]
                if node["Feature"] == "Leaf":
                    value[node_id] = node["Gain"]
                else:
                    yes, no = by_id[node["Yes"]], by_id[node["No"]]
                    value[node_id] = (yes["Cover"] * value[node["Yes"]] + no["Cover"] * value[node["No"]]) / (yes["Cover"] + no["Cover"])
            mean += [float(f"{value[node_id]:.5g}") for node_id in order]
    return {"roots": roots, "f": f, "t": t, "l": left, "d": default, **({"v": mean} if with_means else {})}


def next_node(trees: dict, node: int, row: np.ndarray, n_stored: int) -> int:
    """One step down a tree. One-hot columns (index >= n_stored) are sparse in training: a 0 there is an
    empty cell, which XGBoost treats as missing and sends down the node's default branch d[node]."""
    col = trees["f"][node]
    if col >= n_stored and row[col] == 0:
        return trees["l"][node] + trees["d"][node]
    return trees["l"][node] + (0 if np.float32(row[col]) < np.float32(trees["t"][node]) else 1)


def tree_margins(trees: dict, row: np.ndarray, n_out: int, n_stored: int) -> np.ndarray:
    """Sum of leaf values per output for one preprocessed row (same walk as ui/triage.js)."""
    out = np.zeros(n_out)
    for i, node in enumerate(trees["roots"]):
        while trees["f"][node] >= 0:
            node = next_node(trees, node, row, n_stored)
        out[i % n_out] += trees["t"][node]
    return out


def export_model(pipe, X_one: pd.DataFrame, n_out: int, with_means: bool = False) -> dict:
    trees = export_trees(pipe[-1], with_means)
    prep = export_prep(pipe)
    n_stored = len(prep["numeric"]) + len(prep["indicators"])    # the numeric block, where every cell is stored
    row = pipe[:-1].transform(X_one)
    margin = np.atleast_1d(pipe[-1].predict(row, output_margin=True)[0])
    intercept = margin - tree_margins(trees, row.toarray()[0], n_out, n_stored)   # the constant XGBoost adds, measured not assumed
    return {"n_out": n_out, "n_stored": n_stored, "intercept": [float(v) for v in intercept], "prep": prep, **trees}


def export_prep(pipe) -> dict:
    prep = pipe[0]
    imputer, encoder = prep.named_transformers_["num"][0], prep.named_transformers_["cat"]
    cats = []
    for name, categories, rare in zip(ft.CATEGORICAL_FEATURES, encoder.categories_, encoder.infrequent_categories_):
        rare = set() if rare is None else set(rare)
        cats.append({"name": name, "categories": [c for c in categories if c not in rare], "infrequent": bool(rare)})
    return {"numeric": list(prep.transformers_[0][2]), "medians": [float(v) for v in imputer.statistics_],
            "indicators": [int(i) for i in imputer.indicator_.features_], "categorical": cats}


def rfv_labels(codes: set[str]) -> dict[str, str]:
    """Reason-for-visit names from Appendix II of the NHAMCS documentation ('1545.0 Stomach and abdominal pain ...')."""
    if RFV_LABELS.exists():
        names = json.loads(RFV_LABELS.read_text())
    else:
        import pypdf
        text = " ".join(re.sub(r"\s+", " ", p.extract_text() or "") for p in pypdf.PdfReader(CODEBOOK).pages)
        names = {}
        for code, name in re.findall(r"\b([1-8]\d{3})\.0 ([A-Z][A-Za-z ,/'()\-]{3,90}?)(?= Includes:| Excludes:| [1-8]\d{3}\.\d| PAGE |$)", text):
            names.setdefault(code, re.sub(r"\s+Includes\b.*", "", name).replace(" -", "-").strip(" ,"))
        RFV_LABELS.write_text(json.dumps(names, indent=1, sort_keys=True))
    return {c: names[c] for c in sorted(codes) if c in names}


def results() -> dict:
    """The headline numbers the UI shows, read from the analysis outputs."""
    a = train.OUT / "analysis"
    rows = lambda name: json.loads(pd.read_csv(a / name).to_json(orient="records"))
    tables = {"performance": "test_metrics_with_ci", "outcomes": "outcome_auc", "alerts": "second_look_alert",
              "alerts_by_age": "second_look_alert_by_age", "alert_policies": "second_look_alert_policies",
              "outcome_calibration": "outcome_calibration", "decision_curve": "decision_curve", "fairness": "fairness",
              "temporal": "temporal_validation", "attribution": "attribution", "cohort": "cohort_by_year",
              "high_acuity": "high_acuity_ranking", "ablation": "ablation"}
    return {key: rows(f"{name}.csv") for key, name in tables.items()}


def main() -> None:
    UI.mkdir(exist_ok=True)
    sel = json.loads((train.OUT / "selection.json").read_text())
    osel = json.loads((train.OUT / "outcome_selection.json").read_text())
    name, params = sel["selected_model"], sel["best_params"][sel["selected_model"]]
    if name != "XGBoost" or osel["model"] != "XGBoost":
        raise SystemExit("The UI export handles tree models only.")
    visits, X, level, _, dev = train.load(labelled_only=False)
    has_level = level >= 0
    outcome = ft.outcomes(visits)
    one = X.iloc[:1]

    triage = md.build(name, params).fit(X[dev & has_level], level[dev & has_level])
    models, fitted = {"triage": export_model(triage, one, md.K)}, {"triage": triage}
    for o in outcomes.OUTCOMES:
        fitted[o] = md.build(name, osel["best_params"][o]).fit(X[dev], outcome[o].to_numpy()[dev])
        models[o] = export_model(fitted[o], one, 1, with_means=True)
    # Second-look alert: critical-outcome risk once the nurse's level is known, with the cut-offs fixed on development data
    m = dev & has_level
    X_nurse = X.assign(NURSE_LEVEL=level + 1.0)
    fitted["critical_nurse"] = md.build(name, osel["best_params"]["critical"], numeric=[*ft.NUMERIC_FEATURES, "NURSE_LEVEL"]).fit(
        X_nurse[m], outcome["critical"].to_numpy()[m])
    models["critical_nurse"] = export_model(fitted["critical_nurse"], X_nurse.iloc[:1], 1)

    risks = np.load(train.OUT / "outcome_probabilities.npz")
    low_acuity = risks["oof_with_nurse__critical"][level[m] >= 2]             # development visits the nurse placed at Level 3-5
    cutoffs = [{"rate": r, "cutoff": float(np.quantile(low_acuity, 1 - r))} for r in (0.05, 0.10, 0.20)]
    shown = {c for m in models.values() for cat in m["prep"]["categorical"] if cat["name"] in ("RFV1_3D", "RFV2_3D") for c in cat["categories"]}
    (UI / "model.json").write_text(json.dumps({
        "meta": {"model": name, "trained_on": "NHAMCS 2015-2021", "tested_on": "NHAMCS 2022",
                 "n_development": int(dev.sum()), "n_development_with_level": int((dev & has_level).sum()),
                 "n_test": int((~dev & has_level).sum()), "under_weight": sel["under_weight"],
                 "level_names": ft.LEVEL_NAMES, "history": ft.HISTORY, "alert_cutoffs": cutoffs,
                 "base_rates": {o: float(outcome[o][dev].mean()) for o in outcomes.OUTCOMES},
                 # risk at every percentile of development visits, to place one patient among all visits
                 "risk_percentiles": {o: [float(f"{v:.4g}") for v in np.quantile(risks[f"oof__{o}"], np.linspace(0, 1, 101))]
                                      for o in outcomes.OUTCOMES}},
        "models": models, "rfv": rfv_labels(shown), "results": results()}, separators=(",", ":")))

    # Parity fixtures: raw 2022 visits and what Python predicts for them
    hidden = {"IMMEDR", "ADMIT", "DIEDED", "DOA", "HDSTAT", "ADMITHOS", "OBSHOS", "TRANOTH", "RACERETH", "PAYTYPER",
              "HOSPCODE", "PATWT", "CSTRATM", "CPSUM"}
    raw_cols = [c for c in data.COLUMNS if c not in hidden]
    pick = visits[~dev].sample(N_PARITY, random_state=md.SEED).index
    p = triage.predict_proba(X.loc[pick])
    cases = []
    for j, i in enumerate(pick):
        case = {"raw": json.loads(visits.loc[i, raw_cols].to_json()), "proba": p[j].tolist(),
                "level": int(md.cost_sensitive_predict(p[j:j + 1], sel["under_weight"])[0]) + 1,
                **{o: float(fitted[o].predict_proba(X.loc[[i]])[0, 1]) for o in outcomes.OUTCOMES}}
        if has_level[i]:                                           # with the nurse's level, also check the alert model
            case["raw"]["NURSE_LEVEL"] = int(level[i]) + 1
            case["critical_nurse"] = float(fitted["critical_nurse"].predict_proba(X_nurse.loc[[i]])[0, 1])
        cases.append(case)
    (UI / "parity.json").write_text(json.dumps(cases, separators=(",", ":")))
    size = (UI / "model.json").stat().st_size / 1e6
    print(f"ui/model.json {size:.1f} MB | {sum(len(m['f']) for m in models.values()):,} tree nodes | "
          f"{len(rfv_labels(shown))} of {len(shown)} reason codes named | {N_PARITY} parity cases")


if __name__ == "__main__":
    main()
