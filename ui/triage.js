/* Browser-side copy of triage/features.py and the exported models (ui/model.json).
   tests/ui_parity.js checks that this file gives the same probabilities as Python. */
(function (root) {
  "use strict";
  const BLANK = -9, UNKNOWN = -8;
  const VITALS = { TEMPF: [90, 110], PULSE: [20, 250], RESPR: [4, 80], BPSYS: [50, 300], BPDIAS: [20, 200], POPCT: [50, 100] };
  const CATEGORICAL_RAW = ["SEX", "ARREMS", "AMBTRANSFER", "RESIDNCE", "SEEN72", "EPISODE", "VDAYR"];
  const CODE_NAMES = { "-9": "blank", "-8": "unknown", "-7": "not_applicable" };
  const HISTORY = ["ETOHAB", "ALZHD", "ASTHMA", "CANCER", "CEBVD", "CKD", "COPD", "CHF", "CAD", "DEPRN", "DIABTYP1", "DIABTYP2",
                   "DIABTYP0", "ESRD", "HPE", "EDHIV", "HYPLIPID", "HTN", "OBESITY", "OSA", "OSTPRSIS", "SUBSTAB"];

  const num = (v) => (v === null || v === undefined || v === "" ? NaN : Number(v));
  const between = (v, lo, hi) => v >= lo && v <= hi;                    // false for NaN, like pandas
  const category = (v) => { v = num(v); return Number.isNaN(v) ? "blank" : CODE_NAMES[v] || String(Math.trunc(v)); };
  const rfv3d = (v) => { v = num(v); return Number.isNaN(v) || v <= 0 ? "blank" : String(Math.floor(v / 10)); };

  /* Raw NHAMCS-coded visit -> the model's input features (see triage/features.py for the rules).
     `names` maps a reason-for-visit code to its name; without it the word inputs are simply empty. */
  function buildFeatures(raw, names) {
    const x = {};
    x.AGE = num(raw.AGE);
    const arrival = num(raw.ARRTIME);
    x.ARR_HOUR = arrival === BLANK ? NaN : Math.floor(arrival / 100);
    for (const [col, [lo, hi]] of Object.entries(VITALS)) {
      let v = num(raw[col]);
      if (v === BLANK) v = NaN;
      if (col === "TEMPF") v = v / 10;
      else if ((col === "PULSE" || col === "BPDIAS") && v === 998) v = NaN;
      x[col] = between(v, lo, hi) ? v : NaN;
    }
    x.PULSE_DOPPLER = num(raw.PULSE) === 998 ? 1 : 0;
    const pain = num(raw.PAINSCALE);
    x.PAIN_UNKNOWN = pain === UNKNOWN ? 1 : 0;
    x.PAINSCALE = between(pain, 0, 10) ? pain : NaN;
    x.SHOCK_INDEX = x.PULSE / x.BPSYS;
    x.N_VITALS_MISSING = Object.keys(VITALS).filter((c) => Number.isNaN(x[c])).length;

    const infant = x.AGE === 0 && between(num(raw.AGEDAYS), 0, 90);
    const band = infant ? 0 : x.AGE < 3 ? 1 : x.AGE < 8 ? 2 : 3;
    const flag = (v, danger) => (Number.isNaN(v) ? NaN : danger ? 1 : 0);
    x.DANGER_HR = flag(x.PULSE, x.PULSE > [180, 160, 140, 100][band]);
    x.DANGER_RR = flag(x.RESPR, x.RESPR > [50, 40, 30, 20][band]);
    x.DANGER_SPO2 = flag(x.POPCT, x.POPCT < 92);
    x.N_DANGER = [x.DANGER_HR, x.DANGER_RR, x.DANGER_SPO2].reduce((s, v) => s + (v === 1 ? 1 : 0), 0);

    const recorded = num(raw.NOCHRON) !== 2;                           // 2 = history item left blank
    x.N_CONDITIONS = recorded ? 0 : NaN;
    for (const col of HISTORY) {
      x[col] = recorded ? (num(raw[col]) === 1 ? 1 : 0) : NaN;
      if (recorded) x.N_CONDITIONS += x[col];
    }

    for (const col of CATEGORICAL_RAW) x[col] = category(raw[col]);
    x.RFV1_3D = rfv3d(raw.RFV1);
    x.RFV2_3D = rfv3d(raw.RFV2);
    x.RFV1_MODULE = x.RFV1_3D === "blank" ? "blank" : x.RFV1_3D[0];
    x.N_REASONS = ["RFV1", "RFV2", "RFV3", "RFV4", "RFV5"].filter((c) => num(raw[c]) > 0).length;
    // the names of the first three reasons, as one string; transform() turns it into one column per word
    x.REASON_WORDS = ["RFV1", "RFV2", "RFV3"].map((c) => (names && names[rfv3d(raw[c])]) || "").filter(Boolean).join(" ");
    x.NURSE_LEVEL = between(num(raw.NURSE_LEVEL), 1, 5) ? num(raw.NURSE_LEVEL) : NaN;   // only the alert model reads this
    return x;
  }

  /* The wizard's answers -> one raw NHAMCS-coded visit, so the same decoding rules as the training data apply.
     Answers are plain values: "" or null means not given. */
  function toRaw(a) {
    const value = (v) => (v === "" || v === null || v === undefined ? BLANK : Number(v));
    const age = value(a.age), ambulance = value(a.arrems), temp = value(a.temp), history = value(a.histState);
    const reason = (v) => (value(v) === BLANK ? BLANK : Number(v) * 10);
    const raw = {
      AGE: age === BLANK ? null : Math.min(age, 94),                 // NHAMCS top-codes age
      AGEDAYS: age === 0 ? value(a.infant) : -7,
      SEX: value(a.sex), ARRTIME: value(a.hour) === BLANK ? BLANK : value(a.hour) * 100, VDAYR: value(a.day),
      ARREMS: ambulance, AMBTRANSFER: ambulance === 1 ? value(a.transfer) : -7,   // only asked for ambulance arrivals
      RESIDNCE: value(a.residence), SEEN72: value(a.seen72), EPISODE: value(a.episode),
      TEMPF: temp === BLANK ? BLANK : Math.round((temp * 9 / 5 + 32) * 10),       // entered in Celsius, stored as Fahrenheit x 10
      PULSE: a.doppler ? 998 : value(a.pulse), RESPR: value(a.resp), BPSYS: value(a.sbp), BPDIAS: value(a.dbp),
      POPCT: value(a.spo2), PAINSCALE: value(a.pain),
      RFV1: reason(a.rfv1), RFV2: reason(a.rfv2), RFV3: BLANK, RFV4: BLANK, RFV5: BLANK,
      NOCHRON: history,                                              // 2 not recorded, 1 none, 0 has conditions
      NURSE_LEVEL: value(a.nurse) >= 1 ? value(a.nurse) : null,
    };
    for (const c of HISTORY) raw[c] = history === 0 && (a.conditions || []).includes(c) ? 1 : 0;
    return raw;
  }

  /* Which wizard step still blocks the result: 0 when the age is missing or impossible, otherwise -1. */
  function blockingStep(a) {
    const age = a.age === "" || a.age === null || a.age === undefined ? NaN : Number(a.age);
    return age >= 0 && age <= 120 ? -1 : 0;
  }

  /* Features -> the numeric row the trees read: median fill + missing flags, then one-hot. */
  function transform(x, prep) {
    const row = prep.numeric.map((name, i) => (Number.isNaN(x[name]) ? prep.medians[i] : x[name]));
    for (const i of prep.indicators) row.push(Number.isNaN(x[prep.numeric[i]]) ? 1 : 0);
    for (const cat of prep.categorical) {
      const hit = cat.categories.indexOf(x[cat.name]);
      for (let i = 0; i < cat.categories.length; i++) row.push(i === hit ? 1 : 0);
      if (cat.infrequent) row.push(hit < 0 ? 1 : 0);                    // rare or never-seen code
    }
    // same tokens as the Python side: lower case, runs of three or more letters
    const tokens = new Set((x.REASON_WORDS || "").toLowerCase().match(/[a-z]{3,}/g) || []);
    for (const word of prep.words || []) row.push(tokens.has(word) ? 1 : 0);
    return row.map(Math.fround);                                        // XGBoost compares 32-bit floats
  }

  /* One step down a tree. One-hot columns (index >= n_stored) were sparse in training: a 0 there is an empty
     cell, which XGBoost treats as missing and sends down the node's default branch d[node]. */
  function nextNode(model, node, row) {
    const col = model.f[node];
    if (col >= model.n_stored && row[col] === 0) return model.l[node] + model.d[node];
    return model.l[node] + (row[col] < Math.fround(model.t[node]) ? 0 : 1);
  }

  function margins(model, row) {
    const out = model.intercept.slice();
    for (let i = 0; i < model.roots.length; i++) {
      let node = model.roots[i];
      while (model.f[node] >= 0) node = nextNode(model, node, row);
      out[i % model.n_out] += model.t[node];
    }
    return out;
  }

  function softmax(m) {
    const top = Math.max(...m), e = m.map((v) => Math.exp(v - top)), sum = e.reduce((a, b) => a + b, 0);
    return e.map((v) => v / sum);
  }

  /* Level (1..5) with the lowest expected cost when under-triage costs `underWeight` x over-triage. */
  function costSensitiveLevel(proba, underWeight) {
    let best = 0, bestCost = Infinity;
    for (let p = 0; p < proba.length; p++) {
      let cost = 0;
      for (let t = 0; t < proba.length; t++) cost += proba[t] * (p > t ? underWeight * (p - t) : t - p);
      if (cost < bestCost) { bestCost = cost; best = p; }
    }
    return best + 1;
  }

  /* Which input each column of the transformed row came from. */
  function owners(prep) {
    const out = prep.numeric.slice();
    for (const i of prep.indicators) out.push(prep.numeric[i]);
    for (const cat of prep.categorical) for (let i = 0; i < cat.categories.length + (cat.infrequent ? 1 : 0); i++) out.push(cat.name);
    for (let i = 0; i < (prep.words || []).length; i++) out.push("REASON_WORDS");
    return out;
  }

  /* How much each input moved one risk, in log-odds: at every split on the patient's path, the change in the
     tree's average value is credited to the input that was split on. base + all contributions = the risk's log-odds. */
  function explain(model, row) {
    const owner = owners(model.prep), contrib = {};
    let base = model.intercept[0];
    for (const root of model.roots) {
      let node = root;
      base += model.v[node];
      while (model.f[node] >= 0) {
        const next = nextNode(model, node, row);
        const name = owner[model.f[node]];
        contrib[name] = (contrib[name] || 0) + model.v[next] - model.v[node];
        node = next;
      }
    }
    // the risk is recalibrated on the log-odds scale, so the breakdown is scaled the same way
    const { slope, intercept } = model.calibration || { slope: 1, intercept: 0 };
    for (const name of Object.keys(contrib)) contrib[name] *= slope;
    return { base: intercept + slope * base, contrib };
  }

  /* Raw model output (log-odds) -> risk, after the model's recalibration on recent years. */
  function riskOf(model, row) {
    const { slope, intercept } = model.calibration || { slope: 1, intercept: 0 };
    return 1 / (1 + Math.exp(-(intercept + slope * margins(model, row)[0])));
  }

  function predict(bundle, raw) {
    const features = buildFeatures(raw, bundle.rfv_names), m = bundle.models;
    const rows = { triage: transform(features, m.triage.prep), critical: transform(features, m.critical.prep), admitted: transform(features, m.admitted.prep) };
    const proba = softmax(margins(m.triage, rows.triage));
    const risk = (key) => riskOf(m[key], rows[key]);
    // Second-look alert: only once the nurse has assigned a level, and only meaningful for Level 3-5
    let alert = null;
    if (!Number.isNaN(features.NURSE_LEVEL)) {
      const withNurse = riskOf(m.critical_nurse, transform(features, m.critical_nurse.prep));
      alert = { nurse: features.NURSE_LEVEL, applies: features.NURSE_LEVEL >= 3, risk: withNurse,
                fired: bundle.meta.alert_cutoffs.filter((c) => withNurse >= c.cutoff).map((c) => c.rate) };
    }
    return {
      alert,
      features, proba,
      mostLikely: proba.indexOf(Math.max(...proba)) + 1,
      level: costSensitiveLevel(proba, bundle.meta.under_weight),
      critical: risk("critical"),
      admitted: risk("admitted"),
      why: { critical: explain(m.critical, rows.critical), admitted: explain(m.admitted, rows.admitted) },
    };
  }

  const api = { buildFeatures, transform, predict, costSensitiveLevel, toRaw, blockingStep };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Triage = api;
})(typeof self !== "undefined" ? self : this);
