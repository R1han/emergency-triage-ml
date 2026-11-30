"""Turn raw NHAMCS codes into model inputs, labels and outcomes.

Every rule follows the NHAMCS micro-data documentation (same coding in 2015-2022):

  -9  = Blank                -> missing (NaN)
  -8  = Unknown              -> its own category, or NaN + flag for numbers
  -7  = Not applicable       -> its own category, never imputed
  998 in PULSE / BPDIAS      -> "Doppler / palpated", no number: NaN + flag
  TEMPF                      -> stored x10 (982 = 98.2 F), so 998 there is a valid 99.8 F

Only information available when the patient arrives is used. Deliberately NOT inputs:
payment type (must not influence triage), injury-within-72h (its skip pattern is derived from
diagnoses), race/ethnicity, diagnoses, tests, medicines and outcomes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data

TARGET = "IMMEDR"
LEVELS = [1, 2, 3, 4, 5]
LEVEL_NAMES = {1: "Immediate", 2: "Emergent", 3: "Urgent", 4: "Semi-urgent", 5: "Non-urgent"}
BLANK, UNKNOWN, NOT_APPLICABLE = -9, -8, -7

# Plausible range of each arrival measurement (outside = data-entry error -> NaN)
VITALS = {
    "TEMPF": (90.0, 110.0),   # degrees F after dividing by 10
    "PULSE": (20, 250),
    "RESPR": (4, 80),
    "BPSYS": (50, 300),
    "BPDIAS": (20, 200),
    "POPCT": (50, 100),
}
CATEGORICAL_RAW = ["SEX", "ARREMS", "AMBTRANSFER", "RESIDNCE", "SEEN72", "EPISODE", "VDAYR"]
DANGER = ["DANGER_HR", "DANGER_RR", "DANGER_SPO2"]
# Medical history ticked on the record. Usually known at triage, but the survey abstracts it from the
# whole chart, so a condition first found during the visit could appear: results are reported with and without.
HISTORY = {"ETOHAB": "Alcohol misuse", "ALZHD": "Alzheimer's disease or dementia", "ASTHMA": "Asthma", "CANCER": "Cancer",
           "CEBVD": "Stroke or TIA", "CKD": "Chronic kidney disease", "COPD": "COPD", "CHF": "Heart failure",
           "CAD": "Coronary artery disease or heart attack", "DEPRN": "Depression", "DIABTYP1": "Diabetes type 1",
           "DIABTYP2": "Diabetes type 2", "DIABTYP0": "Diabetes, type unspecified", "ESRD": "End-stage renal disease",
           "HPE": "Pulmonary embolism or DVT", "EDHIV": "HIV infection", "HYPLIPID": "High cholesterol", "HTN": "Hypertension",
           "OBESITY": "Obesity", "OSA": "Obstructive sleep apnea", "OSTPRSIS": "Osteoporosis", "SUBSTAB": "Substance misuse"}

NUMERIC_FEATURES = ["AGE", "ARR_HOUR", *VITALS, "PAINSCALE", "PAIN_UNKNOWN", "PULSE_DOPPLER", "SHOCK_INDEX",
                    "N_VITALS_MISSING", "N_REASONS", *DANGER, "N_DANGER", *HISTORY, "N_CONDITIONS"]
CATEGORICAL_FEATURES = [*CATEGORICAL_RAW, "RFV1_3D", "RFV1_MODULE", "RFV2_3D"]
# The names of the first three reasons for visit, as one string. The pipeline turns it into one column per word,
# so a rare complaint (pooled with other rare codes above) still shares "pain", "chest", "injury" with common ones.
TEXT_FEATURES = ["REASON_WORDS"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES + TEXT_FEATURES

# Feature groups for the ablation study
GROUPS = {
    "vital signs and pain": [*VITALS, "PAINSCALE", "PAIN_UNKNOWN", "PULSE_DOPPLER", "SHOCK_INDEX", "N_VITALS_MISSING",
                             *DANGER, "N_DANGER"],
    "age-adjusted danger flags": [*DANGER, "N_DANGER"],
    "reason for visit": ["RFV1_3D", "RFV1_MODULE", "RFV2_3D", "N_REASONS", "REASON_WORDS"],
    "words of the reason names": ["REASON_WORDS"],
    "medical history": [*HISTORY, "N_CONDITIONS"],
    "arrival mode": ["ARREMS", "AMBTRANSFER"],
    "age": ["AGE"],
}


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype(float)


def _category(s: pd.Series) -> pd.Series:
    """Code -> label. -9 blank, -8 unknown and -7 not applicable stay separate on purpose."""
    names = {BLANK: "blank", UNKNOWN: "unknown", NOT_APPLICABLE: "not_applicable"}
    return _num(s).map(lambda v: "blank" if pd.isna(v) else names.get(int(v), str(int(v)))).astype(object)


def _rfv_3d(s: pd.Series) -> pd.Series:
    """5-digit reason-for-visit code -> its 4-digit '3D' form (15450 -> '1545'); none recorded -> 'blank'."""
    return _num(s).map(lambda v: "blank" if pd.isna(v) or v <= 0 else str(int(v // 10))).astype(object)


def danger_zone(age: pd.Series, age_days: pd.Series, pulse: pd.Series, resp: pd.Series, spo2: pd.Series) -> pd.DataFrame:
    """ESI 'danger zone' vital signs (ESI handbook v4, decision point D): limits depend on age.

    under 3 months: HR > 180, RR > 50 | 3 months-3 years: HR > 160, RR > 40
    3-8 years:      HR > 140, RR > 30 | over 8 years:      HR > 100, RR > 20 | any age: SpO2 < 92%
    Each flag is 1/0, or NaN when that vital sign was not recorded.
    """
    infant = (age == 0) & age_days.between(0, 90)
    bands = [infant, age < 3, age < 8]
    hr_limit = np.select(bands, [180, 160, 140], 100)
    rr_limit = np.select(bands, [50, 40, 30], 20)
    out = pd.DataFrame(index=age.index)
    out["DANGER_HR"] = (pulse > hr_limit).astype(float).where(pulse.notna())
    out["DANGER_RR"] = (resp > rr_limit).astype(float).where(resp.notna())
    out["DANGER_SPO2"] = (spo2 < 92).astype(float).where(spo2.notna())
    return out


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)
    X["AGE"] = _num(df["AGE"])                                   # 0 = under 1 year (valid), top-coded
    X["ARR_HOUR"] = np.floor(_num(df["ARRTIME"]).replace(BLANK, np.nan) / 100)

    for col, (lo, hi) in VITALS.items():
        v = _num(df[col]).replace(BLANK, np.nan)
        if col == "TEMPF":
            v = v / 10.0
        elif col in ("PULSE", "BPDIAS"):
            v = v.where(v != 998)                                # Doppler / palpated: no number recorded
        X[col] = v.where(v.between(lo, hi))
    X["PULSE_DOPPLER"] = (_num(df["PULSE"]) == 998).astype(float)

    pain = _num(df["PAINSCALE"])                                 # 0 = no pain (valid); -8 = unable to rate
    X["PAIN_UNKNOWN"] = (pain == UNKNOWN).astype(float)
    X["PAINSCALE"] = pain.where(pain.between(0, 10))

    X["SHOCK_INDEX"] = X["PULSE"] / X["BPSYS"]
    X["N_VITALS_MISSING"] = X[list(VITALS)].isna().sum(axis=1).astype(float)

    age_days = _num(df["AGEDAYS"]) if "AGEDAYS" in df else pd.Series(np.nan, index=df.index)
    X[DANGER] = danger_zone(X["AGE"], age_days, X["PULSE"], X["RESPR"], X["POPCT"])
    X["N_DANGER"] = X[DANGER].sum(axis=1)                        # missing vital counts as 0 here; flags keep the NaN

    recorded = _num(df["NOCHRON"]) != 2                          # 2 = history item left blank -> all unknown
    for col in HISTORY:
        X[col] = (_num(df[col]) == 1).astype(float).where(recorded)
    X["N_CONDITIONS"] = X[list(HISTORY)].sum(axis=1).where(recorded)

    for col in CATEGORICAL_RAW:
        X[col] = _category(df[col])

    X["RFV1_3D"] = _rfv_3d(df["RFV1"])
    X["RFV2_3D"] = _rfv_3d(df["RFV2"])
    X["RFV1_MODULE"] = X["RFV1_3D"].str[0].where(X["RFV1_3D"] != "blank", "blank")   # symptom / disease / injury ...
    X["N_REASONS"] = sum((_num(df[c]) > 0).astype(float) for c in ["RFV1", "RFV2", "RFV3", "RFV4", "RFV5"])
    names = data.rfv_names()
    X["REASON_WORDS"] = [" ".join(filter(None, (names.get(code, "") for code in codes)))
                         for codes in zip(*(_rfv_3d(df[c]) for c in ["RFV1", "RFV2", "RFV3"]))]
    return X[FEATURES]


def labelled(df: pd.DataFrame) -> pd.Series:
    """True where a real triage level was recorded. IMMEDR 0, 7, -8, -9 carry no level."""
    return _num(df[TARGET]).isin(LEVELS)


def outcomes(df: pd.DataFrame) -> pd.DataFrame:
    """What actually happened to the patient. Used only to judge predictions or as a separate target."""
    n = lambda c: _num(df[c])
    return pd.DataFrame({
        # critical care unit, operating room or cath lab admission, or death in the ED / hospital
        "critical": (n("ADMIT").isin([1, 3, 5]) | (n("DIEDED") == 1) | (n("DOA") == 1) | (n("HDSTAT") == 2)).astype(int),
        # admitted to this hospital, to its observation unit, or transferred to another hospital
        "admitted": ((n("ADMITHOS") == 1) | (n("OBSHOS") == 1) | (n("TRANOTH") == 1)).astype(int),
    }, index=df.index)


def hospital_id(df: pd.DataFrame) -> pd.Series:
    """Hospital codes restart every year, so a hospital is identified by (year, code)."""
    return (_num(df["YEAR"]) * 10000 + _num(df["HOSPCODE"])).astype(int)
