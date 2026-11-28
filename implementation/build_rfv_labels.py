"""Make rfv_labels.json: names for the most common reason-for-visit codes (RFV13D).

Names come from Appendix II of the 2022 NHAMCS documentation (documenationml.pdf), where each
code is listed as e.g. "1545.0 Stomach and abdominal pain, cramps and spasms".
RFV13D stores that code without the decimal point (1545). Run once: python build_rfv_labels.py
"""
import json
import re
from pathlib import Path

import pandas as pd
import pypdf

import prepare_data as prep

PDF = Path(__file__).resolve().parent.parent / "documenationml.pdf"
OUT = Path(__file__).resolve().parent / "rfv_labels.json"
TOP_N = 80

text = " ".join(re.sub(r"\s+", " ", p.extract_text() or "") for p in pypdf.PdfReader(PDF).pages)
names: dict[str, str] = {}
for code, name in re.findall(r"\b([1-8]\d{3})\.0 ([A-Z][A-Za-z ,/'()\-]{3,90}?)(?= Includes:| Excludes:| [1-8]\d{3}\.\d| PAGE |$)", text):
    names.setdefault(code, name.strip(" ,"))

raw = prep.load_raw()
lab = raw[raw[prep.TARGET].isin(prep.LEVELS)]
top = pd.to_numeric(lab["RFV13D"], errors="coerce").dropna().astype(int).value_counts().head(TOP_N)
labels = {str(c): names.get(str(c), f"Reason code {c}") for c in top.index if c > 0}
OUT.write_text(json.dumps(labels, indent=2))
print(f"{len(labels)} codes, {sum(not v.startswith('Reason code') for v in labels.values())} named -> {OUT.name}")
for c, n in list(labels.items())[:15]:
    print(c, n)
