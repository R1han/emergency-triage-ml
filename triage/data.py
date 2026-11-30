"""Download the CDC NHAMCS Emergency Department public-use files (2015-2022) and pool them.

Run:  python -m triage.data      (downloads ~30 MB of zips once, writes data/pooled.csv.gz)

Only the columns this project uses are kept. Codes are left exactly as the CDC wrote them
(-9 blank, -8 unknown, -7 not applicable); triage/features.py decodes them.
"""
from __future__ import annotations

import json
import re
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
POOLED = ROOT / "data" / "pooled.csv.gz"
CODEBOOK = ROOT / "docs" / "nhamcs_2022_documentation.pdf"
RFV_NAMES = Path(__file__).resolve().parent / "rfv_names.json"
BASE_URL = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/dataset_documentation/nhamcs/sas/"
YEARS = list(range(2015, 2023))
TEST_YEAR = 2022

COLUMNS = [
    "IMMEDR",                                                                    # target: nurse triage level
    "AGE", "AGEDAYS", "SEX", "ARRTIME", "VDAYR", "ARREMS", "AMBTRANSFER", "RESIDNCE", "SEEN72", "EPISODE",
    "TEMPF", "PULSE", "RESPR", "BPSYS", "BPDIAS", "POPCT", "PAINSCALE",
    "RFV1", "RFV2", "RFV3", "RFV4", "RFV5",
    # medical history ("Does patient have:" checkboxes); NOCHRON = 2 means the whole item was left blank
    "ETOHAB", "ALZHD", "ASTHMA", "CANCER", "CEBVD", "CKD", "COPD", "CHF", "CAD", "DEPRN", "DIABTYP1", "DIABTYP2",
    "DIABTYP0", "ESRD", "HPE", "EDHIV", "HYPLIPID", "HTN", "OBESITY", "OSA", "OSTPRSIS", "SUBSTAB", "NOCHRON",
    "ADMIT", "DIEDED", "DOA", "HDSTAT", "ADMITHOS", "OBSHOS", "TRANOTH",         # outcomes: never model inputs
    "RACERETH", "PAYTYPER",                                                      # fairness audit only: never model inputs
    "HOSPCODE", "PATWT", "CSTRATM", "CPSUM",                                     # survey design
    "REGION", "MSA", "VMONTH",                                                   # hospital context and month
]


def _stem(year: int) -> str:
    return "ed2015-sas" if year == 2015 else f"ed{year}_sas"      # the CDC named 2015 differently


def download(year: int) -> Path:
    """Fetch and unzip one year's SAS file if it is not already in data/raw."""
    path = RAW / f"{_stem(year)}.sas7bdat"
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        zip_path = RAW / f"{_stem(year)}.zip"
        request = urllib.request.Request(BASE_URL + zip_path.name, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=300) as response:
            zip_path.write_bytes(response.read())
        with zipfile.ZipFile(zip_path) as z:
            z.extract(path.name, RAW)
    return path


def load_year(year: int) -> pd.DataFrame:
    df = pd.read_sas(download(year), format="sas7bdat", encoding="latin-1")
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"NHAMCS {year} lacks columns {missing}")
    out = df[COLUMNS].copy()
    out["ARRTIME"] = pd.to_numeric(out["ARRTIME"], errors="coerce")           # HHMM, stored as text
    out.insert(0, "YEAR", year)
    return out


def load_pooled(refresh: bool = False) -> pd.DataFrame:
    """All visits of all years (labelled or not), one row per visit, cached as a compressed CSV."""
    if POOLED.exists() and not refresh:
        return pd.read_csv(POOLED)
    pooled = pd.concat([load_year(y) for y in YEARS], ignore_index=True)
    pooled.to_csv(POOLED, index=False)
    return pooled


def rfv_names() -> dict[str, str]:
    """Reason-for-visit code -> name, e.g. "1545" -> "Stomach and abdominal pain, cramps and spasms".

    Read once from Appendix II of the NHAMCS documentation and kept in triage/rfv_names.json."""
    if not RFV_NAMES.exists():
        import pypdf
        text = " ".join(re.sub(r"\s+", " ", p.extract_text() or "") for p in pypdf.PdfReader(CODEBOOK).pages)
        names: dict[str, str] = {}
        for code, name in re.findall(r"\b([1-8]\d{3})\.0 ([A-Z][A-Za-z ,/'()\-]{3,90}?)(?= Includes:| Excludes:| [1-8]\d{3}\.\d| PAGE |$)", text):
            names.setdefault(code, re.sub(r"\s+Includes\b.*", "", name).replace(" -", "-").strip(" ,"))
        RFV_NAMES.write_text(json.dumps(names, indent=1, sort_keys=True))
    return json.loads(RFV_NAMES.read_text())


if __name__ == "__main__":
    d = load_pooled(refresh=True)
    print(f"{len(d):,} visits, {d.shape[1]} columns -> {POOLED}")
    print(d.groupby("YEAR").size().to_string())
