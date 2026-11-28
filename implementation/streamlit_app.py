"""Streamlit demo: suggest an emergency triage level from information known at arrival.

Run:  streamlit run streamlit_app.py
Needs models/triage_model.joblib (python train_models.py) and rfv_labels.json (python build_rfv_labels.py).
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

import prepare_data as prep

HERE = Path(__file__).resolve().parent
NA, UNKNOWN, BLANK = prep.NOT_APPLICABLE, prep.UNKNOWN, prep.BLANK
LEVEL_ICON = {1: ":material/emergency:", 2: ":material/warning:", 3: ":material/schedule:",
              4: ":material/hourglass_empty:", 5: ":material/check_circle:"}

st.set_page_config(page_title="Emergency triage prediction", page_icon=":material/local_hospital:", layout="wide")


@st.cache_resource
def load_model():
    return joblib.load(HERE / "models" / "triage_model.joblib")


@st.cache_data
def load_meta() -> dict:
    return json.loads((HERE / "models" / "triage_model_meta.json").read_text())


@st.cache_data
def load_safety() -> dict | None:
    path = HERE / "models" / "safety.json"    # written by advanced_analysis.py
    return json.loads(path.read_text()) if path.exists() else None


def safety_level(proba, under_weight: float) -> int:
    """Lowest expected cost when under-triage costs `under_weight` x over-triage (same rule as advanced_analysis.py)."""
    k = len(proba)
    cost = [[(under_weight * (p - t) if p > t else (t - p)) for p in range(k)] for t in range(k)]
    expected = [sum(proba[t] * cost[t][p] for t in range(k)) for p in range(k)]
    return expected.index(min(expected)) + 1


@st.cache_data
def load_rfv_labels() -> dict[int, str]:
    return {int(k): v for k, v in json.loads((HERE / "rfv_labels.json").read_text()).items()}


def to_raw_row(f: dict) -> pd.DataFrame:
    """Write the form answers with NHAMCS codes, so prepare_data cleans them exactly like the training data."""
    def code(v, scale=1):
        return BLANK if v is None else round(v * scale)

    reasons = [f["reason"], *f["more_reasons"]][:5]
    row = {
        "AGE": f["age"], "ARRTIME": f["arrival"].hour * 100 + f["arrival"].minute, "VDAYR": f["weekday"],
        "TEMPF": code(f["temp"], 10), "PULSE": 998 if f["doppler"] else code(f["pulse"]),
        "RESPR": code(f["resp"]), "BPSYS": code(f["sbp"]), "BPDIAS": code(f["dbp"]), "POPCT": code(f["spo2"]),
        "PAINSCALE": f["pain"], "SEX": f["sex"], "ARREMS": f["arrems"], "AMBTRANSFER": f["transfer"],
        "RESIDNCE": f["residence"], "PAYTYPER": f["payment"], "SEEN72": f["seen72"], "EPISODE": f["episode"],
        "INJURY72": f["injury72"], "RFV13D": reasons[0],
    }
    for i in range(5):
        row[f"RFV{i + 1}"] = reasons[i] * 10 if i < len(reasons) else BLANK   # 5-digit code, e.g. 1545 -> 15450
    return pd.DataFrame([row])


st.title("Emergency triage priority prediction")
st.caption("Suggests a triage level (1 Immediate to 5 Non-urgent) from information known at arrival. "
           "Trained on the CDC NHAMCS 2022 emergency department file. Research prototype only, not for clinical use.")

predict_tab, model_tab = st.tabs(["Predict", "Model performance"])

with predict_tab:
    rfv = load_rfv_labels()
    yes_no_unknown = {"Yes": 1, "No": 2, "Unknown": UNKNOWN}

    with st.form("patient"):
        st.subheader("Patient and arrival")
        patient_name = st.text_input("Patient name", max_chars=60, placeholder="e.g. Ravi Kumar", key="patient_name",
                                     help="Shown with the result only. Not used by the model and not saved.")
        c1, c2, c3 = st.columns(3)
        age = c1.number_input("Age (years)", 0, 94, 45, help="NHAMCS top-codes age at 94; 0 = under 1 year")
        sex = c2.segmented_control("Sex", ["Female", "Male"], default="Female", required=True)
        arrival_mode = c3.segmented_control("Arrived by ambulance", list(yes_no_unknown), default="No", required=True)
        c1, c2, c3 = st.columns(3)
        arrival = c1.time_input("Arrival time", dt.time(13, 0))
        weekday = c2.selectbox("Day of week", ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], index=1)
        transfer = c3.segmented_control("Transferred from another facility", list(yes_no_unknown), default="No", required=True,
                                        help="Only used when the patient arrived by ambulance")

        st.subheader("Vital signs at triage")
        # Every box starts at a normal value so its +/- buttons work; missing readings are marked below instead.
        c1, c2, c3 = st.columns(3)
        temp = c1.number_input("Temperature (F)", 89.0, 106.0, 98.6, 0.1, format="%.1f", key="temp")
        pulse = c2.number_input("Heart rate (/min)", 20, 250, 88, key="pulse")
        resp = c3.number_input("Respiratory rate (/min)", 4, 80, 18, key="resp")
        c1, c2, c3 = st.columns(3)
        sbp = c1.number_input("Systolic BP (mmHg)", 50, 300, 130, key="sbp")
        dbp = c2.number_input("Diastolic BP (mmHg)", 20, 200, 80, key="dbp")
        spo2 = c3.number_input("Oxygen saturation (%)", 50, 100, 98, key="spo2")
        not_recorded = st.pills("Not recorded (treated as missing, like blank -9 in the data)",
                                ["Temperature", "Heart rate", "Respiratory rate", "Systolic BP", "Diastolic BP", "Oxygen saturation"],
                                selection_mode="multi", key="not_recorded")
        missing = set(not_recorded or [])
        temp, pulse, resp = (None if "Temperature" in missing else temp), (None if "Heart rate" in missing else pulse), \
            (None if "Respiratory rate" in missing else resp)
        sbp, dbp, spo2 = (None if "Systolic BP" in missing else sbp), (None if "Diastolic BP" in missing else dbp), \
            (None if "Oxygen saturation" in missing else spo2)
        doppler = st.checkbox("Pulse could only be found by Doppler or palpation (no number)")

        pain_options = ["Not recorded", "Unable to rate", *[str(i) for i in range(11)]]
        pain = st.select_slider("Pain score (0-10)", pain_options, value="3")

        st.subheader("Reason for visit and history")
        codes = list(rfv)
        reason = st.selectbox("Main reason for visit", codes, format_func=lambda c: rfv[c])
        more = st.multiselect("Other reasons (optional, up to 4)", codes, format_func=lambda c: rfv[c], max_selections=4)
        c1, c2, c3 = st.columns(3)
        seen72 = c1.segmented_control("Seen in this ED in the last 72 hours", list(yes_no_unknown), default="No", required=True)
        episode = c2.segmented_control("Visit type", ["Initial", "Follow-up", "Unknown"], default="Initial", required=True)
        injury72 = c3.selectbox("Injury in the last 72 hours", ["Not an injury visit", "Yes", "No", "Unknown"])
        c1, c2 = st.columns(2)
        residence = c1.selectbox("Residence", ["Private residence", "Nursing home", "Homeless", "Other", "Unknown"])
        payment = c2.selectbox("Expected payment", ["Private insurance", "Medicare", "Medicaid or CHIP", "Worker's compensation",
                                                    "Self-pay", "No charge / charity", "Other", "Unknown"], index=2)

        submitted = st.form_submit_button("Predict triage level", type="primary", icon=":material/stethoscope:")

    if submitted:
        ambulance = yes_no_unknown[arrival_mode]
        form = {
            "age": age, "sex": 1 if sex == "Female" else 2, "arrems": ambulance,
            "transfer": yes_no_unknown[transfer] if ambulance == 1 else NA,   # skip pattern: -7 when not by ambulance
            "arrival": arrival, "weekday": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].index(weekday) + 1,
            "temp": temp, "pulse": pulse, "resp": resp, "sbp": sbp, "dbp": dbp, "spo2": spo2, "doppler": doppler,
            "pain": {"Not recorded": BLANK, "Unable to rate": UNKNOWN}.get(pain, int(pain) if pain.isdigit() else BLANK),
            "reason": reason, "more_reasons": [c for c in more if c != reason],
            "seen72": yes_no_unknown[seen72], "episode": {"Initial": 1, "Follow-up": 2, "Unknown": UNKNOWN}[episode],
            "injury72": {"Not an injury visit": BLANK, "Yes": 1, "No": 2, "Unknown": UNKNOWN}[injury72],
            "residence": {"Private residence": 1, "Nursing home": 2, "Homeless": 3, "Other": 4, "Unknown": UNKNOWN}[residence],
            "payment": [1, 2, 3, 4, 5, 6, 7, UNKNOWN][["Private insurance", "Medicare", "Medicaid or CHIP", "Worker's compensation",
                                                       "Self-pay", "No charge / charity", "Other", "Unknown"].index(payment)],
        }
        X = prep.build_features(to_raw_row(form))
        proba = load_model().predict_proba(X)[0]
        level = int(proba.argmax()) + 1

        name = patient_name.strip()
        st.subheader(f"Suggested triage level for {name}" if name else "Suggested triage level")
        st.caption(f"Age {age}, {sex.lower()}, arrived {arrival.strftime('%H:%M')} on {weekday}")
        safety = load_safety()
        c1, c2 = st.columns([1, 2])
        with c1:
            st.metric(f"Most likely: Level {level}", prep.LEVEL_NAMES[level], border=True, icon=LEVEL_ICON[level],
                      help=f"Highest-probability level ({proba.max():.0%})")
            if safety:
                safe = safety_level(list(proba), safety["under_weight"])
                st.metric(f"Safety-adjusted: Level {safe}", prep.LEVEL_NAMES[safe], border=True, icon=LEVEL_ICON[safe],
                          help=f"Treats under-triage as {safety['under_weight']}x worse than over-triage. "
                               "On the test set this cut under-triage from 26% to 15% with no loss in macro-F1.")
                in_set = [l for l, p in zip(prep.LEVELS, proba) if 1 - p <= safety["conformal_thresholds"][l - 1]]
                st.metric("Plausible levels (90%)", ", ".join(str(l) for l in in_set) or "none", border=True,
                          help="Conformal prediction set: built so that it contains the nurse's level for about "
                               "90% of patients at every level. More levels = more uncertainty. Level 1 is included "
                               "often, because catching 90% of the rare Level 1 patients needs a wide net.")
                if safe < level:
                    st.warning("The safety-adjusted level is more urgent than the most likely level.",
                               title="Possible under-triage", icon=":material/warning:")
        with c2:
            probs = pd.DataFrame({"Level": [f"{l} {prep.LEVEL_NAMES[l]}" for l in prep.LEVELS], "Probability": proba})
            st.bar_chart(probs, x="Level", y="Probability", horizontal=True, sort=False, height=260,
                         alt="Bar chart of the predicted probability for each triage level")
        with st.expander("Inputs as the model sees them"):
            st.dataframe(X.T.rename(columns={0: "value"}).astype(str), alt="Model input features for this patient")

with model_tab:
    meta = load_meta()
    m = meta["test_metrics"]
    st.subheader(f"{meta['model']}, tested on {meta['n_test']:,} held-out visits")
    with st.container(horizontal=True):
        st.metric("Accuracy", f"{m['accuracy']:.0%}", border=True)
        st.metric("Macro-F1", f"{m['macro_f1']:.2f}", border=True)
        st.metric("Weighted kappa", f"{m['weighted_kappa']:.2f}", border=True)
        st.metric("Under-triage rate", f"{m['undertriage_rate']:.0%}", border=True)
    recall = pd.DataFrame({"Level": [f"{l} {prep.LEVEL_NAMES[l]}" for l in prep.LEVELS],
                           "Recall": [m[f"recall_L{l}"] for l in prep.LEVELS]})
    st.bar_chart(recall, x="Level", y="Recall", sort=False, height=240, alt="Recall for each triage level on the test set")
    c1, c2 = st.columns(2)
    c1.image(str(HERE / "outputs" / "confusion_matrix.png"), alt="Confusion matrix of the model on the test set")
    c2.image(str(HERE / "outputs" / "feature_importance.png"), alt="Top 15 features by permutation importance")
    comparison = pd.read_csv(HERE / "outputs" / "model_comparison.csv")
    st.dataframe(comparison[["model", "cv_macro_f1", "test_accuracy", "test_macro_f1", "test_weighted_kappa",
                             "test_undertriage_rate", "test_recall_L1"]].round(3),
                 hide_index=True, alt="Comparison of all trained models")
