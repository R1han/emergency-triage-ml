// The wizard's logic without a browser: answers -> model input, step blocking, and the alert.
// Run after `python -m triage.export_ui`:   node tests/ui_wizard.js
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const Triage = require("../ui/triage.js");

const bundle = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "ui", "model.json"), "utf8"));
const code = (re) => Object.entries(bundle.rfv).find(([, name]) => re.test(name))[0];
// A filled-in wizard, as the page collects it: every value is a string, "" means not given.
const chest = { age: "68", infant: "200", sex: "2", arrems: "1", transfer: "2", temp: "37.1", pulse: "118", resp: "24", sbp: "92", dbp: "58",
                spo2: "91", doppler: false, pain: "8", rfv1: code(/^Chest pain/), rfv2: code(/^Shortness of breath/), histState: "0",
                conditions: ["HTN", "CAD"], seen72: "2", episode: "1", residence: "1", day: "2", hour: "13", nurse: "" };
const ankle = { ...chest, age: "27", arrems: "2", temp: "36.8", pulse: "78", resp: "16", sbp: "124", dbp: "78", spo2: "99", pain: "6",
                rfv1: code(/^Ankle symptoms/), rfv2: "", histState: "1", conditions: [] };

// ---- answers -> raw visit
let raw = Triage.toRaw(chest);
assert.strictEqual(raw.AGE, 68);
assert.strictEqual(raw.TEMPF, 988, "37.1 C is stored as 98.8 F x 10");
assert.strictEqual(raw.ARRTIME, 1300);
assert.strictEqual(raw.AMBTRANSFER, 2, "asked because the patient came by ambulance");
assert.strictEqual(raw.RFV1, Number(chest.rfv1) * 10);
assert.deepStrictEqual([raw.NOCHRON, raw.HTN, raw.CAD, raw.COPD], [0, 1, 1, 0]);
assert.strictEqual(raw.NURSE_LEVEL, null);

raw = Triage.toRaw(ankle);
assert.strictEqual(raw.AMBTRANSFER, -7, "not applicable without an ambulance");
assert.strictEqual(raw.RFV2, -9);
assert.deepStrictEqual([raw.NOCHRON, raw.HTN], [1, 0]);

raw = Triage.toRaw({ ...chest, temp: "", pulse: "", doppler: true, pain: "-8", histState: "2", conditions: ["HTN"], age: "104" });
assert.deepStrictEqual([raw.TEMPF, raw.PULSE, raw.PAINSCALE], [-9, 998, -8], "empty = not taken; Doppler = 998; unable to rate = -8");
assert.deepStrictEqual([raw.NOCHRON, raw.HTN], [2, 0], "ticked conditions are ignored unless 'has conditions' is chosen");
assert.strictEqual(raw.AGE, 94, "age is top-coded like the survey");
assert.deepStrictEqual([Triage.toRaw({ ...chest, age: "0", infant: "45" }).AGEDAYS, Triage.toRaw(chest).AGEDAYS], [45, -7]);

// what the model then sees
let f = Triage.buildFeatures(Triage.toRaw({ ...chest, temp: "", pulse: "", doppler: true, pain: "-8", histState: "2" }));
assert.ok(Number.isNaN(f.TEMPF) && Number.isNaN(f.PULSE) && Number.isNaN(f.PAINSCALE) && Number.isNaN(f.N_CONDITIONS));
assert.deepStrictEqual([f.PULSE_DOPPLER, f.PAIN_UNKNOWN, f.N_VITALS_MISSING], [1, 1, 2]);
f = Triage.buildFeatures(Triage.toRaw(chest));
assert.deepStrictEqual([f.TEMPF, f.DANGER_HR, f.DANGER_RR, f.DANGER_SPO2, f.N_CONDITIONS, f.ARR_HOUR], [98.8, 1, 1, 1, 2, 13]);
assert.deepStrictEqual([f.SEX, f.ARREMS, f.AMBTRANSFER, f.RFV2_3D], ["2", "1", "2", chest.rfv2]);

// ---- step blocking
assert.strictEqual(Triage.blockingStep({ age: "" }), 0);
assert.strictEqual(Triage.blockingStep({ age: "-3" }), 0);
assert.strictEqual(Triage.blockingStep({ age: "0" }), -1, "a newborn is a valid age");
assert.strictEqual(Triage.blockingStep(chest), -1);

// ---- end to end
const sick = Triage.predict(bundle, Triage.toRaw(chest)), well = Triage.predict(bundle, Triage.toRaw(ankle));
for (const r of [sick, well]) {
  assert.ok(Math.abs(r.proba.reduce((a, b) => a + b, 0) - 1) < 1e-9);
  assert.ok(r.level >= 1 && r.level <= r.mostLikely, "the suggested level is never less urgent than the most likely one");
}
assert.ok(sick.level < well.level && sick.critical > 10 * well.critical && sick.admitted > well.admitted);
assert.strictEqual(sick.alert, null, "no alert without the nurse's level");

// ---- second-look alert
const cutoffs = bundle.meta.alert_cutoffs;
assert.deepStrictEqual(cutoffs.map((c) => c.rate), [0.05, 0.1, 0.2]);
assert.ok(cutoffs[0].cutoff > cutoffs[1].cutoff && cutoffs[1].cutoff > cutoffs[2].cutoff, "fewer alerts need a higher cut-off");
const flagged = Triage.predict(bundle, Triage.toRaw({ ...chest, nurse: "3" })).alert;
assert.ok(flagged.applies && flagged.fired.includes(0.1), "a shocked 68-year-old placed at Level 3 is flagged");
const quiet = Triage.predict(bundle, Triage.toRaw({ ...ankle, nurse: "4" })).alert;
assert.ok(quiet.applies && quiet.fired.length === 0, "a well 27-year-old with an ankle injury is not");
assert.strictEqual(Triage.predict(bundle, Triage.toRaw({ ...chest, nurse: "2" })).alert.applies, false, "Level 1-2 is already urgent");
assert.ok(flagged.fired.every((rate, i) => i === 0 || flagged.fired[i - 1] < rate) && flagged.risk > quiet.risk);
console.log("wizard logic: all checks passed");
