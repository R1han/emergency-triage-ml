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

  /* Raw NHAMCS-coded visit -> the model's input features (see triage/features.py for the rules). */
  function buildFeatures(raw) {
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
    return x;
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
    return row.map(Math.fround);                                        // XGBoost compares 32-bit floats
  }

  function margins(model, row) {
    const out = model.intercept.slice();
    for (let i = 0; i < model.roots.length; i++) {
      let node = model.roots[i];
      while (model.f[node] >= 0) node = model.l[node] + (row[model.f[node]] < Math.fround(model.t[node]) ? 0 : 1);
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
        const next = model.l[node] + (row[model.f[node]] < Math.fround(model.t[node]) ? 0 : 1);
        const name = owner[model.f[node]];
        contrib[name] = (contrib[name] || 0) + model.v[next] - model.v[node];
        node = next;
      }
    }
    return { base, contrib };
  }

  function predict(bundle, raw) {
    const features = buildFeatures(raw), m = bundle.models;
    const rows = { triage: transform(features, m.triage.prep), critical: transform(features, m.critical.prep), admitted: transform(features, m.admitted.prep) };
    const proba = softmax(margins(m.triage, rows.triage));
    const risk = (key) => 1 / (1 + Math.exp(-margins(m[key], rows[key])[0]));
    return {
      features, proba,
      mostLikely: proba.indexOf(Math.max(...proba)) + 1,
      level: costSensitiveLevel(proba, bundle.meta.under_weight),
      critical: risk("critical"),
      admitted: risk("admitted"),
      why: { critical: explain(m.critical, rows.critical), admitted: explain(m.admitted, rows.admitted) },
    };
  }

  const api = { buildFeatures, transform, predict, costSensitiveLevel };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Triage = api;
})(typeof self !== "undefined" ? self : this);
