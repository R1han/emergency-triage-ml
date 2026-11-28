"""Step 1: load the NHAMCS 2022 ED file and build model inputs.

Every rule below follows the 2022 NHAMCS micro-data file documentation (codebook):

  -9  = Blank (field left empty)          -> missing (NaN)
  -8  = Unknown (recorder did not know)   -> its own value: "unknown" category, or NaN + flag for numbers
  -7  = Not applicable (skip pattern)     -> its own "not applicable" category, never imputed
  empty cell                              -> only in medicine-detail columns; those columns are not used
  998 in PULSE / BPDIAS                   -> "Doppler / palpated", no number: NaN + its own flag
  TEMPF                                   -> stored x10 (982 = 98.2 F), so 998 there is the valid 99.8 F
  INJURY72                                -> file uses -9 (not -7) for non-injury visits; kept as a category

Only information available when the patient arrives is used (no diagnoses, tests,
medicines or outcomes), so there is no leakage from later in the visit.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "ed2022_sas.csv"

TARGET = "IMMEDR"
LEVELS = [1, 2, 3, 4, 5]
LEVEL_NAMES = {1: "Immediate", 2: "Emergent", 3: "Urgent", 4: "Semi-urgent", 5: "Non-urgent"}

BLANK, UNKNOWN, NOT_APPLICABLE = -9, -8, -7

# Numeric arrival measurements and the plausible range of each (outside = data-entry error -> NaN)
VITALS = {
    "TEMPF": (90.0, 110.0),   # degrees F after dividing by 10
    "PULSE": (20, 250),
    "RESPR": (4, 80),
    "BPSYS": (50, 300),
    "BPDIAS": (20, 200),
    "POPCT": (50, 100),
}

# Categorical arrival facts. Their -8 / -7 codes are kept as categories, -9 becomes "blank".
CATEGORICAL_RAW = ["SEX", "ARREMS", "AMBTRANSFER", "RESIDNCE", "PAYTYPER", "SEEN72",
                   "EPISODE", "INJURY72", "VDAYR"]

NUMERIC_FEATURES = ["AGE", "ARR_HOUR", *VITALS, "PAINSCALE",
                    "PAIN_UNKNOWN", "PULSE_DOPPLER", "SHOCK_INDEX", "N_VITALS_MISSING", "N_REASONS"]
CATEGORICAL_FEATURES = [*CATEGORICAL_RAW, "RFV1_3D", "RFV1_MODULE"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def load_raw(path: Path = DATA) -> pd.DataFrame:
    # keep_default_na=False: nothing is silently turned into NaN; the codes are handled below
    return pd.read_csv(path, low_memory=False, keep_default_na=False, na_values=[""],
                       encoding="utf-8-sig")


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype(float)


def _category(s: pd.Series) -> pd.Series:
    """Code -> label. -9 blank, -8 unknown and -7 not applicable stay separate on purpose."""
    s = _num(s)
    names = {BLANK: "blank", UNKNOWN: "unknown", NOT_APPLICABLE: "not_applicable"}
    return s.map(lambda v: "blank" if pd.isna(v) else names.get(int(v), str(int(v)))).astype(object)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=df.index)

    # Age: 0 = under 1 year (valid), top-coded at 94
    X["AGE"] = _num(df["AGE"])

    # Arrival time HHMM -> hour; -9 = blank
    arr = _num(df["ARRTIME"]).replace(BLANK, np.nan)
    X["ARR_HOUR"] = np.floor(arr / 100)

    # Vital signs
    for col, (lo, hi) in VITALS.items():
        v = _num(df[col]).replace(BLANK, np.nan)
        if col == "TEMPF":
            v = v / 10.0
        elif col in ("PULSE", "BPDIAS"):
            v = v.where(v != 998)            # Doppler / palpated: no number recorded
        X[col] = v.where(v.between(lo, hi))
    X["PULSE_DOPPLER"] = (_num(df["PULSE"]) == 998).astype(float)  # weak pulse -> clinically urgent

    # Pain: 0 = no pain (valid); -8 unknown kept as its own flag (patient may be unable to answer)
    pain = _num(df["PAINSCALE"])
    X["PAIN_UNKNOWN"] = (pain == UNKNOWN).astype(float)
    X["PAINSCALE"] = pain.where(pain.between(0, 10))

    X["SHOCK_INDEX"] = X["PULSE"] / X["BPSYS"]
    X["N_VITALS_MISSING"] = X[list(VITALS)].isna().sum(axis=1).astype(float)

    for col in CATEGORICAL_RAW:
        X[col] = _category(df[col])

    # Reason for visit (patient's own complaint, recorded at arrival)
    rfv1 = _num(df["RFV1"])
    X["RFV1_3D"] = _category(df["RFV13D"])
    X["RFV1_MODULE"] = rfv1.map(lambda v: "blank" if pd.isna(v) or v < 0 else str(int(v // 10000)))
    X["N_REASONS"] = sum((_num(df[c]) > 0).astype(float) for c in ["RFV1", "RFV2", "RFV3", "RFV4", "RFV5"])

    return X[FEATURES]


def load_dataset(path: Path = DATA):
    """X, y for visits with a usable triage level. IMMEDR 0, 7, -8, -9 = no level recorded."""
    raw = load_raw(path)
    labelled = raw[raw[TARGET].isin(LEVELS)].reset_index(drop=True)
    return build_features(labelled), labelled[TARGET].astype(int), raw


def missing_report(raw: pd.DataFrame) -> pd.DataFrame:
    """How each code appears in the raw input columns of the labelled visits."""
    lab = raw[raw[TARGET].isin(LEVELS)]
    cols = ["AGE", "ARRTIME", *VITALS, "PAINSCALE", *CATEGORICAL_RAW, "RFV1"]
    rows = []
    for c in cols:
        v = _num(lab[c])
        rows.append({"column": c, "blank_-9": int((v == BLANK).sum()), "unknown_-8": int((v == UNKNOWN).sum()),
                     "not_applicable_-7": int((v == NOT_APPLICABLE).sum()),
                     "doppler_998": int((v == 998).sum()) if c in ("PULSE", "BPDIAS") else 0,
                     "empty_cell": int(lab[c].isna().sum())})
    out = pd.DataFrame(rows).set_index("column")
    out["truly_missing_%"] = (100 * (out["blank_-9"] + out["unknown_-8"] + out["doppler_998"]) / len(lab)).round(1)
    # INJURY72 is only asked for injury visits (INJPOISAD 1-3); elsewhere -9 means "not asked".
    # INJPOISAD is used here for reporting only, never as a model input (it is built from diagnoses).
    asked = _num(lab["INJPOISAD"]).isin([1, 2, 3])
    inj = _num(lab["INJURY72"])[asked]
    out.loc["INJURY72", "truly_missing_%"] = round(100 * inj.isin([BLANK, UNKNOWN]).mean(), 1)
    return out


if __name__ == "__main__":
    X, y, raw = load_dataset()
    print("raw file:", raw.shape, "| labelled visits:", len(X), "| features:", X.shape[1])
    print(y.value_counts().sort_index().rename(LEVEL_NAMES).to_string())
    print(missing_report(raw).to_string())
