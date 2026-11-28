// The browser code (ui/triage.js) must give the same numbers as Python for real 2022 visits.
// Run after `python -m triage.export_ui`:   node tests/ui_parity.js
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const Triage = require("../ui/triage.js");

const ui = path.join(__dirname, "..", "ui");
const bundle = JSON.parse(fs.readFileSync(path.join(ui, "model.json"), "utf8"));
const cases = JSON.parse(fs.readFileSync(path.join(ui, "parity.json"), "utf8"));

let worst = 0;
for (const c of cases) {
  const got = Triage.predict(bundle, c.raw);
  const diffs = [...got.proba.map((p, i) => Math.abs(p - c.proba[i])), Math.abs(got.critical - c.critical), Math.abs(got.admitted - c.admitted)];
  if (c.critical_nurse !== undefined) diffs.push(Math.abs(got.alert.risk - c.critical_nurse));   // alert model, given the nurse's level
  else assert.strictEqual(got.alert, null, "no nurse level, so no alert");
  worst = Math.max(worst, ...diffs);
  assert.strictEqual(got.level, c.level, `level differs for ${JSON.stringify(c.raw)}`);
  // the "why" breakdown must add up to the risk it explains
  for (const key of ["critical", "admitted"]) {
    const total = got.why[key].base + Object.values(got.why[key].contrib).reduce((a, b) => a + b, 0);
    const logit = Math.log(got[key] / (1 - got[key]));
    assert.ok(Math.abs(total - logit) < 0.01, `${key} factors sum to ${total}, risk log-odds is ${logit}`);
  }
}
assert.ok(worst < 1e-4, `largest probability difference ${worst}`);
console.log(`${cases.length} visits match Python (largest probability difference ${worst.toExponential(1)})`);
