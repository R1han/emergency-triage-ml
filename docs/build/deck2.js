// Builds docs/Triage_Study_Method_Results_App.pptx.  Run:  node deck2.js
const L = require("./deck_lib.js");
const { make, fit, stat, bullets, caption, iconCircle, tbl, finish, titleSlide } = L;
const OUT = require("path").join(__dirname, "..", "Triage_Study_Method_Results_App.pptx");

(async () => {
  const { pres, C } = make("Emergency triage priority prediction  |  Method, results, app");
  const content = (section, title, notes) => {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    s.addNotes(notes);
    return s;
  };
  const panel = (s, x, y, w, h, fill, name) => s.addShape("roundRect", { x, y, w, h, rectRadius: 0.08, fill: { color: fill || "F3F4FD" }, line: { color: fill || "F3F4FD", width: 0.75 }, objectName: name || "panel" });
  const txt = (s, t, x, y, w, h, o = {}) => s.addText(t, { x, y, w, h, fontSize: o.size || 14, bold: !!o.bold, italic: !!o.italic, color: o.color || "141A3C", align: o.align || "left", valign: o.valign || "top", margin: 0, isTextBox: true, objectName: o.name || "text", ...(o.font ? { fontFace: o.font } : {}) });

  // 1 Title
  titleSlide(pres, "Method, results and the Triage Desk app",
    "This deck covers how the study was built, what it found and the browser app that puts the models in front of a reader. The first deck covers the problem and the literature. Author, guide and institute details are placeholders to be filled in.");

  // 2 Study design
  pres.addSection({ title: "Method" });
  let s = content("Method", "Study design",
    "Visits from 2015 to 2021 are used to build and tune the models, and 2022 is a single final test. The triage task uses visits with a recorded level and the outcome task uses every visit. Tuning holds out whole hospitals, and the confidence intervals resample whole hospitals too.");
  fit(s, "fig_study_design", 0.5, 1.2, 6.5, 3.8, "Study design diagram");
  bullets(s, ["Development 2015-2021: 128,076 visits", "Test 2022, used once: 16,025 visits", "Two tasks, one validation scheme"], 7.2, 1.5, 2.3, 3.2, { size: 14, gap: 10 });

  // 3 Data and cohort
  s = content("Method", "Data and cohort by year",
    "The data are 144,101 emergency visits from 2015 to 2022, of which 99,241 have a recorded triage level. The share with a level fell from about 72% to about 64% over the years. Critical outcomes and admissions became more common from 2020, which is why the risks are recalibrated later.");
  const yrs = ["2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022"];
  s.addChart(pres.charts.LINE, [
    { name: "Admitted (% of all visits)", labels: yrs, values: [10.5, 10.0, 11.6, 13.7, 12.6, 14.9, 14.5, 14.5] },
    { name: "Critical outcome (% of all visits)", labels: yrs, values: [2.1, 2.3, 2.4, 2.8, 2.5, 4.1, 3.2, 3.7] },
  ], { x: 0.5, y: 1.2, w: 5.8, h: 3.8, chartColors: ["98A2B8", "5563F5"], lineSize: 3, lineDataSymbolSize: 7,
    showLegend: true, legendPos: "b", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: "141A3C",
    catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, catAxisLabelColor: "141A3C", valAxisLabelFontFace: "+mn-lt", valAxisLabelFontSize: 12, valAxisLabelColor: "141A3C",
    showValue: true, dataLabelPosition: "t", dataLabelFontSize: 11, dataLabelFontFace: "+mn-lt", dataLabelColor: "141A3C", dataLabelFormatCode: "0.0",
    valGridLine: { color: "E5E7EB", size: 0.5 }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 18,
    showTitle: true, title: "Outcome rates by year, all visits (%)", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: "141A3C" });
  stat(s, C, 6.6, 1.2, 2.9, 1.1, "144,101", "visits in 2015-2022", { numSize: 28 });
  stat(s, C, 6.6, 2.45, 2.9, 1.1, "99,241", "with a recorded triage level", { numSize: 28 });
  stat(s, C, 6.6, 3.7, 2.9, 1.1, "71.7% to 63.7%", "share with a level, 2015 to 2022", { numSize: 22 });

  // 4 Decoding and feature groups
  s = content("Method", "Decoding survey codes and inputs",
    "The survey stores missing and special values as codes, so each one is decoded by a fixed rule rather than treated as a number. Blank becomes missing, unknown becomes its own category, and a pulse of 998 means it was taken by Doppler. The 52 inputs fall into a few groups, all known at arrival.");
  panel(s, 0.5, 1.2, 4.4, 3.75, "F3F4FD", "codes panel");
  txt(s, "Survey codes decoded", 0.7, 1.3, 4.0, 0.35, { size: 18, bold: true, color: "5563F5" });
  bullets(s, ["-9 blank: missing value", "-8 unknown: its own category, or missing plus a flag for numbers", "-7 not applicable: its own category, never filled in", "Pulse 998: Doppler, no number; flagged", "Temperature stored times 10", "Implausible values: set to missing"], 0.7, 1.8, 4.0, 3.1, { size: 14, gap: 5 });
  stat(s, C, 5.15, 1.2, 1.9, 1.1, "52", "input fields", { numSize: 30 });
  txt(s, "Feature groups", 7.2, 1.25, 2.3, 0.35, { size: 16, bold: true });
  const grp = ["Vital signs and pain", "Danger-zone flags", "Reason for visit", "Medical history", "Arrival mode", "Age and sex"];
  grp.forEach((g, i) => {
    const x = 5.15 + (i % 2) * 2.2, y = 2.5 + Math.floor(i / 2) * 0.82;
    panel(s, x, y, 2.1, 0.7, "DDE0FD", "group " + g);
    txt(s, g, x + 0.1, y, 1.9, 0.7, { size: 13, bold: true, valign: "middle", align: "left" });
  });
  txt(s, "Reason for visit enters as codes and as the words of their names.", 5.15, 4.98, 4.35, 0.3, { size: 12, italic: true, color: "6B7280" });
  // move the feature-groups header text out of the way (rendered inside stat row region)
  // (header placed at right of stat)

  // 5 Models and decision rule
  s = content("Method", "Models and the decision rule",
    "Four models from different families are compared with a baseline that always says Level 3: logistic regression is linear, random forest is bagging, XGBoost is boosting and the neural network is the fourth. Every model is tuned by grid search. A stacking model then combines the four, using a logistic regression trained on their out-of-fold probabilities with hospitals held out. Stacking is best by a small margin, but XGBoost is the model deployed in the app, because the app runs tree models in the browser and the gain is small. No class weights are used. Instead a cost-sensitive decision rule counts under-triage as twice as costly, chosen on development data so over-triage stays within 35%.");
  const mods = [["Baseline", "always Level 3", "", "", false], ["Logistic regression", "linear", "C = 0.1", "0.982", false], ["Random forest", "bagging", "min leaf 5", "0.985", false], ["XGBoost [6]", "boosting", "depth 4, rate 0.1", "0.971", true], ["Neural network", "neural network", "alpha 0.0001", "0.983", false], ["Stacking", "stacking", "all four models", "0.966", false]];
  mods.forEach((m, i) => {
    const x = 0.5 + i * 1.516, hi = m[4];
    panel(s, x, 1.2, 1.42, 2.0, hi ? "5563F5" : "F3F4FD", "model card " + m[0]);
    txt(s, m[0], x + 0.08, 1.27, 1.26, 0.5, { size: 14, bold: true, color: hi ? "FFFFFF" : "141A3C" });
    txt(s, m[1], x + 0.08, 1.78, 1.26, 0.28, { size: 12, bold: true, color: hi ? "DDE0FD" : "5563F5" });
    txt(s, m[2], x + 0.08, 2.08, 1.26, 0.28, { size: 12, color: hi ? "DDE0FD" : "6B7280" });
    if (m[3]) {
      txt(s, m[3], x + 0.08, 2.4, 1.26, 0.45, { size: 26, bold: true, color: hi ? "FFFFFF" : "5563F5", font: "Cambria" });
      txt(s, "CV log loss", x + 0.08, 2.88, 1.26, 0.28, { size: 12, color: hi ? "DDE0FD" : "6B7280" });
    }
  });
  panel(s, 0.5, 3.35, 4.4, 1.85, "2F3A8F", "rule panel");
  txt(s, "Decision rule for under-triage [12]", 0.65, 3.43, 4.1, 0.35, { size: 16, bold: true, color: "FFFFFF" });
  bullets(s, ["Probabilities are not reweighted; the model is fitted as is", "Under-triage costs 2 times over-triage, the lowest weight that keeps over-triage within 35%"], 0.65, 3.85, 4.1, 1.3, { size: 14, gap: 6, color: "FFFFFF" });
  panel(s, 5.1, 3.35, 4.4, 1.85, "2F3A8F", "stacking panel");
  txt(s, "Stacking and what is deployed", 5.25, 3.43, 4.1, 0.35, { size: 16, bold: true, color: "FFFFFF" });
  bullets(s, ["Stacking: a logistic regression on the four models' out-of-fold probabilities", "XGBoost is deployed: the app runs tree models, and the stacking gain is small"], 5.25, 3.85, 4.1, 1.3, { size: 14, gap: 6, color: "FFFFFF" });

  // 6 Validation design
  s = content("Method", "Validation design",
    "Three safeguards make the numbers harder to flatter. Every model is tuned by grid search, and each combination of settings is scored by 5-fold cross-validation with whole hospitals held out, so the model never sees a hospital it is scored on. 2022 is a later year used only once. Intervals come from resampling whole hospitals. A random split gives slightly better scores than hospital folds, which is why it is not used.");
  const vs = [["1", "Hospitals held out", "Grid search for every model, scored by 5-fold cross-validation with whole hospitals held out"], ["2", "Later test year", "2022 used once, after every choice was fixed"], ["3", "Cluster bootstrap", "1,000 replicates resampling whole hospitals"]];
  vs.forEach((v, i) => {
    const x = 0.5 + i * 3.05;
    panel(s, x, 1.2, 2.9, 1.7, "F3F4FD", "validation card " + v[0]);
    iconCircle(s, C, x + 0.15, 1.3, 0.5, v[0]);
    txt(s, v[1], x + 0.8, 1.3, 2.0, 0.5, { size: 16, bold: true, valign: "middle" });
    txt(s, v[2], x + 0.15, 1.95, 2.6, 0.9, { size: 13 });
  });
  txt(s, "Why random splits flatter (development data)", 0.5, 3.1, 9, 0.35, { size: 16, bold: true });
  tbl(s, ["Setting", "Log loss", "Weighted kappa", "Macro F1"], [
    ["Hospitals held out (used)", "0.971", "0.455", "0.377"],
    ["Random folds, hospitals shared", "0.962", "0.461", "0.385"],
  ], 0.5, 3.5, 9, [3.9, 1.7, 1.9, 1.5], { size: 13, rowH: 0.36, name: "random vs hospital table" });
  txt(s, "Random folds look better, because the same hospital sits on both sides.", 0.5, 4.8, 9, 0.35, { size: 13, italic: true, color: "6B7280" });

  // 7 Task 1 results
  pres.addSection({ title: "Results" });
  s = content("Results", "Task 1: reproducing the nurse",
    "On the 2022 test the four models perform alike: weighted kappa about 0.46, which is moderate agreement with the nurse. XGBoost is the best single model on cross-validated log loss, not on this table. The stacking model, which combines the four, is best by a modest margin, with kappa 0.478, but XGBoost stays the deployed model because the app runs tree models and the gain is small. Level 1 patients are found rarely, about one in eight. The baseline has low under-triage only because it never goes below Level 3.");
  tbl(s, ["Model", "Family", "Macro F1", "Kappa", "Under", "Over", "Level 1 recall"], [
    ["Baseline (always 3)", "-", "0.137", "0.000", "0.170", "0.307", "0.000"],
    ["Logistic regression", "linear", "0.375", "0.462", "0.229", "0.161", "0.101"],
    ["Random forest", "bagging", "0.341", "0.424", "0.239", "0.156", "0.058"],
    [{ text: "XGBoost (deployed)", options: { bold: true } }, { text: "boosting", options: { bold: true } }, { text: "0.383", options: { bold: true } }, { text: "0.460", options: { bold: true } }, { text: "0.229", options: { bold: true } }, { text: "0.160", options: { bold: true } }, { text: "0.122", options: { bold: true } }],
    ["Neural network (MLP)", "neural net", "0.379", "0.460", "0.229", "0.163", "0.086"],
    ["Stacking (all four)", "stacking", "0.394", "0.478", "0.230", "0.154", "0.115"],
  ], 0.5, 1.25, 6.2, [1.7, 0.9, 0.75, 0.65, 0.6, 0.6, 1.0], { size: 12, rowH: 0.4, name: "model comparison table" });
  caption(s, "2022 test, 10,207 visits. Under = model less urgent than the nurse; over = more urgent. Kappa is weighted. Stacking has the best kappa, 0.478 (0.450 to 0.506), but XGBoost is deployed.", 0.5, 4.2, 6.2, 0.8, { size: 12 });
  stat(s, C, 7.0, 1.25, 2.5, 1.5, "0.460", "weighted kappa, XGBoost (0.433 to 0.487)", { numSize: 34, labelSize: 12 });
  stat(s, C, 7.0, 2.95, 2.5, 1.5, "0.122", "Level 1 recall (0.062 to 0.205)", { numSize: 34, labelSize: 12 });
  caption(s, "Intervals resample whole hospitals.", 7.0, 4.55, 2.5, 0.3, { size: 12 });

  // 8 Confusion matrix
  s = content("Results", "Where the model agrees with the nurse",
    "Most agreement sits at Levels 3 and 4, which are the commonest. Few Level 1 patients are identified from arrival data alone. Even so, the probabilities rank high-acuity patients well: the area under the curve is 0.816 for Level 1 and 0.821 for Levels 1 and 2.");
  fit(s, "fig_confusion_matrix", 0.5, 1.2, 6.6, 3.7, "Confusion matrix of predicted and nurse triage level");
  stat(s, C, 7.3, 1.2, 2.2, 1.15, "0.816", "AUC, Level 1 vs rest (0.766 to 0.871)", { numSize: 30, labelSize: 12 });
  stat(s, C, 7.3, 2.5, 2.2, 1.15, "0.821", "AUC, Level 1-2 vs rest (0.803 to 0.838)", { numSize: 30, labelSize: 12 });
  stat(s, C, 7.3, 3.8, 2.2, 1.15, "0.122", "Level 1 recall, most likely level", { numSize: 30, labelSize: 12 });

  // 9 Under/over trade
  s = content("Results", "Under-triage is a trade, not a free gain",
    "The cost-sensitive rule cuts under-triage from 0.229 to 0.132, but over-triage rises from 0.160 to 0.279 on the same visits. It also catches more high-acuity patients, 0.444 against 0.265, and agreement with the nurse falls a little. Lower under-triage is bought with more over-triage.");
  fit(s, "fig_cost_tradeoff", 0.5, 1.2, 4.9, 3.7, "Under-triage and over-triage against cost weight");
  tbl(s, ["2022 test", "Most likely", "Cost-sensitive"], [
    ["Under-triage", "0.229", "0.132"],
    ["Over-triage", "0.160", "0.279"],
    ["High-acuity sensitivity", "0.265", "0.444"],
    ["Weighted kappa", "0.460", "0.414"],
  ], 5.7, 1.3, 3.8, [1.6, 1.0, 1.2], { size: 12, rowH: 0.42, name: "tradeoff table" });
  txt(s, "Change with the rule: under-triage -0.097 (-0.105 to -0.089), over-triage +0.119 (+0.109 to +0.129).", 5.7, 3.6, 3.8, 1.2, { size: 13 });

  // Class imbalance
  s = content("Results", "Handling class imbalance: SMOTE tested",
    "Level 1 and 2 patients are rare, so two standard remedies were tested on development data with hospitals held out. SMOTE, applied to training folds only, raises Level 1 recall by about one point while log loss and calibration get worse. Class weights find more Level 1 patients but damage calibration badly and raise both under- and over-triage. The project keeps honest probabilities and applies the cost of under-triage when choosing the level. SMOTE fits poorly because most inputs are categories, where averaging two patients gives a meaningless one, and because the alert and risk scores depend on calibrated probabilities.");
  const used = { bold: true };
  tbl(s, ["Approach", "Log loss", "ECE", "Kappa", "Level 1 recall", "Under", "Over"], [
    ["No rebalancing, most likely level", "0.971", "0.009", "0.455", "0.106", "0.209", "0.187"],
    [{ text: "No rebalancing + cost rule (used)", options: used }, { text: "0.971", options: used }, { text: "0.009", options: used }, { text: "0.394", options: used }, { text: "0.106", options: used }, { text: "0.120", options: used }, { text: "0.317", options: used }],
    ["Class weights, most likely level", "1.262", "0.062", "0.440", "0.263", "0.262", "0.251"],
    ["SMOTE, most likely level", "0.994", "0.025", "0.444", "0.116", "0.212", "0.190"],
  ], 0.5, 1.2, 9, [3.2, 0.9, 0.8, 0.8, 1.3, 1.0, 1.0], { size: 12, rowH: 0.36, name: "imbalance table" });
  caption(s, "Development data, hospitals held out; SMOTE applied to training folds only. ECE = calibration error.", 0.5, 3.05, 9, 0.28, { size: 12 });
  txt(s, "Why SMOTE fits this data poorly", 0.5, 3.4, 9, 0.3, { size: 16, bold: true });
  bullets(s, ["Most inputs are categories: interpolating two patients gives a meaningless one", "The alert and risk scores depend on calibrated probabilities"], 0.5, 3.75, 9, 0.8, { size: 14, gap: 4 });
  panel(s, 0.5, 4.55, 9, 0.65, "2F3A8F", "imbalance conclusion panel");
  txt(s, "Not adopted: SMOTE adds about one point of Level 1 recall but worsens log loss and calibration. Keep honest probabilities and apply the under-triage cost in the rule.", 0.65, 4.58, 8.7, 0.6, { size: 14, bold: true, color: "FFFFFF", valign: "middle" });

  // 10 Calibration
  s = content("Results", "Calibration of the triage model",
    "A probability is useful only if it means what it says. For each level the average predicted probability is close to how often that level was observed in 2022. The expected calibration error is 0.014 on the test year and 0.009 on development data.");
  fit(s, "fig_calibration", 0.5, 1.2, 9.0, 2.2, "Calibration of predicted level probabilities");
  stat(s, C, 0.5, 3.65, 2.1, 1.25, "0.014", "calibration error, 2022 test", { numSize: 30, labelSize: 12 });
  stat(s, C, 2.8, 3.65, 2.1, 1.25, "0.009", "calibration error, development", { numSize: 30, labelSize: 12 });
  stat(s, C, 5.1, 3.65, 2.1, 1.25, "0.924", "log loss, 2022 test", { numSize: 30, labelSize: 12 });
  stat(s, C, 7.4, 3.65, 2.1, 1.25, "0.971", "log loss, development", { numSize: 30, labelSize: 12 });

  // 11 Task 2 ranking
  s = content("Results", "Task 2: who becomes critical",
    "The model that copies the nurse ranks outcomes worse than the nurse's own level, with an AUC of 0.699 against 0.763 for critical outcome. A model trained directly on outcomes ranks better, 0.846, and best when it also sees the nurse's level, 0.865. The same order holds for admission.");
  fit(s, "fig_outcome_ranking", 0.9, 1.15, 8.2, 2.9, "Ranking of critical outcome and admission by AUC");
  stat(s, C, 0.5, 4.15, 2.1, 1.0, "0.763", "nurse level, critical", { numSize: 24, labelSize: 12 });
  stat(s, C, 2.8, 4.15, 2.1, 1.0, "0.699", "copying the nurse (-0.064)", { numSize: 24, labelSize: 12 });
  stat(s, C, 5.1, 4.15, 2.1, 1.0, "0.846", "outcome model (+0.084)", { numSize: 24, labelSize: 12 });
  stat(s, C, 7.4, 4.15, 2.1, 1.0, "0.865", "plus nurse level (+0.102)", { numSize: 24, labelSize: 12 });

  // 12 Outcome calibration
  s = content("Results", "Outcome risks and recalibration",
    "Critical outcomes became more common from 2020, so a model trained on older years under-predicts in 2022. Recalibrating on the two most recent development years brings the observed-to-expected ratio for critical outcome from 1.231 to 1.057, and for admission from 1.058 to 1.005. Ranking is not changed by recalibration.");
  fit(s, "fig_outcome_calibration", 0.5, 1.2, 5.4, 2.7, "Outcome calibration before and after recalibration");
  tbl(s, ["Observed/expected", "Before", "After"], [
    ["Critical outcome", "1.231", "1.057"],
    ["Hospital admission", "1.058", "1.005"],
  ], 6.1, 1.3, 3.4, [1.9, 0.75, 0.75], { size: 12, rowH: 0.45, name: "observed expected table" });
  txt(s, "After recalibration the calibration slope is 0.975 for both outcomes.", 6.1, 3.0, 3.4, 0.8, { size: 13 });
  stat(s, C, 0.5, 4.05, 4.3, 0.95, "3.7% vs 3.5%", "critical: observed vs mean predicted risk", { numSize: 24, labelSize: 12 });
  stat(s, C, 5.0, 4.05, 4.5, 0.95, "14.5% vs 14.4%", "admitted: observed vs mean predicted risk", { numSize: 24, labelSize: 12 });

  // 13 Decision curve
  s = content("Results", "Is the risk score worth acting on?",
    "A decision curve asks how many patients per 1,000 benefit net of false alarms when you act at a given risk. The outcome model beats both nurse-based rules at 5% and 10% risk. Adding the nurse's level helps a little more at 5%. Flagging everyone is worse than the model at every threshold shown.");
  fit(s, "fig_decision_curve", 0.5, 1.2, 4.9, 3.7, "Decision curve for critical outcome");
  tbl(s, ["Net benefit per 1,000", "At 5%", "At 10%"], [
    ["Flag everyone", "-9.8", "-65.9"],
    ["Nurse Level 1-2", "14.8", "6.2"],
    ["Nurse Level 1-3", "4.8", "-33.5"],
    ["Outcome model", "17.9", "10.8"],
    ["Model + nurse level", "19.8", "11.4"],
  ], 5.7, 1.3, 3.8, [2.0, 0.9, 0.9], { size: 12, rowH: 0.4, name: "net benefit table" });
  txt(s, "Critical outcome; risk threshold at which one acts.", 5.7, 3.9, 3.8, 0.6, { size: 12, color: "6B7280", italic: true });

  // 14 Second-look alert
  s = content("Results", "The second-look alert",
    "In 2022, 415 patients had a critical outcome and 185 of them had been placed at Level 3 to 5. The alert looks only at patients the nurse put at Level 3 to 5 and flags those whose risk passes a cut-off fixed on development data. At the standard setting it raises about 12 alerts per 100 patients and catches about half of the missed critical patients.");
  fit(s, "fig_alert", 0.5, 1.2, 5.6, 2.6, "Alert trade-off and alert by age group");
  stat(s, C, 6.4, 1.2, 3.1, 1.15, "185 of 415", "critical patients were given Level 3-5", { numSize: 28, labelSize: 12 });
  stat(s, C, 6.4, 2.55, 3.1, 1.15, "52.4%", "caught at 12.1 alerts per 100 (43.6 to 61.1)", { numSize: 28, labelSize: 12 });
  tbl(s, ["Planned alert rate", "Alerts per 100", "Critical caught", "Alerts that are critical"], [
    ["5%", "6.0", "33.5%", "12.2%"],
    ["10% (standard)", "12.1", "52.4%", "9.5%"],
    ["20%", "24.0", "74.6%", "6.8%"],
  ], 0.5, 3.95, 9, [2.4, 2.0, 2.2, 2.4], { size: 12, rowH: 0.3, name: "alert table" });

  // 15 Drivers
  s = content("Results", "What drives the predictions",
    "The words of the reason for visit carry the most weight, about 31% of the attribution for triage level. Taking the whole reason-for-visit group out drops weighted kappa from 0.455 to 0.261, far more than removing any other group. Vital signs matter less than one might expect, and medical history adds little to the triage level.");
  fit(s, "fig_attribution", 0.5, 1.2, 4.4, 2.9, "SHAP feature attribution by input");
  fit(s, "fig_ablation", 5.1, 1.2, 4.4, 2.3, "Feature-group ablation");
  stat(s, C, 0.5, 4.2, 4.4, 0.85, "31%", "of triage-level SHAP attribution from reason-name words [7]", { numSize: 22, labelSize: 12 });
  stat(s, C, 5.1, 4.2, 4.4, 0.85, "0.455 to 0.261", "weighted kappa without reason for visit", { numSize: 22, labelSize: 12 });

  // SHAP summary
  s = content("Results", "SHAP summary: critical-outcome model",
    "A standard SHAP summary plot for the critical-outcome model, computed on 3,000 visits from 2022. Each dot is one visit. Its position shows how much that input moved the predicted risk, and its colour shows the value of the input. The plot lists each reason word separately, so age appears at the top; grouped together, the reason-name words carry the most weight (20.0%), followed by arrival by ambulance (12.3%) and age (11.7%), as in the attribution table.");
  fit(s, "fig_shap_summary", 0.5, 1.2, 5.5, 4.0, "SHAP summary plot for the critical-outcome model");
  stat(s, C, 6.3, 1.2, 3.2, 1.0, "20.0%", "all reason-name words together, share of attribution", { numSize: 26, labelSize: 12 });
  stat(s, C, 6.3, 2.35, 3.2, 1.0, "12.3%", "arrival by ambulance", { numSize: 26, labelSize: 12 });
  stat(s, C, 6.3, 3.5, 3.2, 1.0, "11.7%", "age", { numSize: 26, labelSize: 12 });
  txt(s, "SHAP [7]; 3,000 visits from 2022.", 6.3, 4.65, 3.2, 0.5, { size: 12, italic: true, color: "6B7280" });

  // 16 Robustness
  s = content("Results", "Robustness and national estimates",
    "The ranking holds year by year, with critical-outcome AUC between 0.851 and 0.870 for test years 2018 to 2022. It also holds when a whole US region is left out of training, with critical AUC from 0.796 to 0.883. Survey weights give national estimates close to the sample ones.");
  fit(s, "fig_temporal", 0.5, 1.15, 5.2, 2.2, "Year-by-year validation");
  fit(s, "fig_region", 5.9, 1.15, 3.6, 2.2, "Region-held-out validation");
  caption(s, "Train on earlier years, test on each later year.", 0.5, 3.38, 5.2, 0.3, { size: 12 });
  caption(s, "One region held out, tested on 2022.", 5.9, 3.38, 3.6, 0.3, { size: 12 });
  stat(s, C, 0.5, 3.85, 2.9, 1.2, "0.862", "national critical AUC (0.844 to 0.880)", { numSize: 28, labelSize: 12 });
  stat(s, C, 3.55, 3.85, 2.9, 1.2, "0.486", "national weighted kappa (0.456 to 0.514)", { numSize: 28, labelSize: 12 });
  stat(s, C, 6.6, 3.85, 2.9, 1.2, "0.128", "national under-triage, cost rule (0.113 to 0.145)", { numSize: 28, labelSize: 12 });

  // 17 Fairness
  s = content("Results", "Performance by group",
    "Errors are similar across groups, but ranking is weakest for patients 65 and over, with a critical AUC of 0.768 against about 0.85 for younger patients. Race and payer are not inputs, yet they are audited afterwards. Small groups have wide uncertainty, so single differences should be read with care.");
  tbl(s, ["Group (2022 test)", "Visits", "Under", "Over", "High-acuity sens.", "Critical AUC", "Critical O/E"], [
    ["All", "10,207", "0.132", "0.279", "0.444", "0.846", "1.124"],
    ["Age under 18", "2,046", "0.156", "0.296", "0.311", "0.855", "1.092"],
    ["Age 18-64", "6,070", "0.123", "0.288", "0.418", "0.843", "1.189"],
    [{ text: "Age 65 and over", options: { bold: true } }, "2,091", "0.136", "0.239", "0.543", { text: "0.768", options: { bold: true, color: "C2410C" } }, "1.066"],
    ["Female", "5,356", "0.124", "0.273", "0.417", "0.865", "1.092"],
    ["Male", "4,851", "0.141", "0.287", "0.469", "0.826", "1.154"],
    ["Non-Hispanic White", "5,599", "0.130", "0.270", "0.451", "0.826", "1.231"],
    ["Non-Hispanic Black", "2,438", "0.134", "0.306", "0.467", "0.887", "0.879"],
    ["Hispanic", "1,741", "0.138", "0.282", "0.344", "0.866", "0.935"],
  ], 0.5, 1.2, 9, [2.3, 0.9, 0.9, 0.9, 1.5, 1.3, 1.2], { size: 12, rowH: 0.33, name: "fairness table" });
  caption(s, "Cost-sensitive level for triage columns; outcome model for critical columns. O/E = observed over expected.", 0.5, 4.6, 9, 0.5, { size: 12 });

  // 18 Ideas tested
  s = content("Results", "Ideas tested, adopted or not",
    "Several reasonable ideas were tested and left out because they did not help. A children-only model and an over-65-only model both ranked worse than the all-ages model. Wider tuning, weighting recent years and age-specific alert cut-offs did not help either. Class-imbalance methods were also tested: SMOTE and class weights both worsened the probabilities, so neither was used. Two ideas were adopted: the words of the reason names, and recalibrating on the two latest years.");
  const no = { color: "6B7280" }, yes = { bold: true, color: "5563F5" };
  tbl(s, ["Idea", "Result", "Decision"], [
    ["Children-only model", "Critical AUC 0.829 vs 0.865, all-ages model", { text: "Not adopted", options: no }],
    ["Over-65-only model", "Critical AUC 0.793 vs 0.803, all-ages model", { text: "Not adopted", options: no }],
    ["Wider tuning", "Critical AUC 0.866 vs 0.867", { text: "Not adopted", options: no }],
    ["Recency weighting", "2022 critical AUC 0.851 vs 0.855; O/E 1.18 vs 1.06", { text: "Not adopted", options: no }],
    ["Age-specific alert cut-offs", "Critical caught 0.422 vs 0.524 with one cut-off", { text: "Not adopted", options: no }],
    ["SMOTE", "Level 1 recall 0.116 vs 0.106; log loss 0.994 vs 0.971", { text: "Not adopted", options: no }],
    ["Class weights", "Level 1 recall 0.263, but log loss 1.262 vs 0.971", { text: "Not adopted", options: no }],
    ["Words of the reason names", "Critical AUC 0.867 vs 0.861; triage log loss 0.971 vs 0.978", { text: "Adopted", options: yes }],
    ["Two-year recalibration", "2022 critical O/E 1.231 to 1.057", { text: "Adopted", options: yes }],
  ], 0.5, 1.2, 9, [2.6, 4.7, 1.7], { size: 12, rowH: 0.36, leftAll: true, name: "experiments table" });
  caption(s, "Model comparisons use development data with hospitals held out; O/E = observed over expected.", 0.5, 4.9, 9, 0.3, { size: 12 });

  // 19 App
  pres.addSection({ title: "App" });
  s = content("App", "Triage Desk: assess and alert",
    "Triage Desk is a browser app. A five-step wizard takes the patient's arrival details, a review step lets the user check them, and the result shows the triage prediction with a live second-look alert. It runs the exported models directly in the browser, and its output is verified to match the Python models.");
  fit(s, "app_assess", 0.5, 1.15, 4.4, 3.4, "Triage Desk screenshot: assessment wizard");
  fit(s, "app_alert", 5.1, 1.15, 4.4, 3.4, "Triage Desk screenshot: second-look alert");
  caption(s, "Five-step wizard and review step", 0.5, 4.6, 4.4, 0.25, { size: 12, align: "center" });
  caption(s, "Live second-look alert", 5.1, 4.6, 4.4, 0.25, { size: 12, align: "center" });
  txt(s, "Runs the exported models in the browser, verified to match the Python models.", 0.5, 4.9, 9, 0.3, { size: 13, bold: true });

  s = content("App", "Triage Desk: performance and about",
    "The app also shows how the models performed on the 2022 test set and explains what they are and are not. It is a research prototype for decision support only, and it is not for clinical use.");
  fit(s, "app_performance", 0.5, 1.15, 4.4, 3.4, "Triage Desk screenshot: performance page");
  fit(s, "app_about", 5.1, 1.15, 4.4, 3.4, "Triage Desk screenshot: about page");
  caption(s, "Performance of the exported models", 0.5, 4.6, 4.4, 0.25, { size: 12, align: "center" });
  caption(s, "About: scope and limits", 5.1, 4.6, 4.4, 0.25, { size: 12, align: "center" });
  txt(s, "Research prototype, not for clinical use.", 0.5, 4.9, 9, 0.3, { size: 13, bold: true });

  // 20 Limitations
  pres.addSection({ title: "Close" });
  s = content("Close", "Limitations",
    "These results come from a national survey and one test year, not from a live emergency department, so they show promise rather than proof. Level 1 patients are rarely found from arrival data and ranking is weakest for older patients. The app is for research use only.");
  const lim = [["Survey data", "NHAMCS abstracts charts; history may include items found during the visit."],
    ["One test year", "2022 is a single year, not a prospective trial."],
    ["Excluded visits", "Visits without a usable triage level are left out of task 1."],
    ["Level 1 rarely found", "Level 1 recall is 0.122 from arrival data."],
    ["Older patients", "Critical AUC is 0.768 for age 65 and over."],
    ["Not for clinical use", "A research prototype; no live deployment."]];
  lim.forEach((l, i) => {
    const x = 0.5 + (i % 3) * 3.05, y = 1.25 + Math.floor(i / 3) * 1.9;
    panel(s, x, y, 2.9, 1.7, "F3F4FD", "limit card " + l[0]);
    iconCircle(s, C, x + 0.15, y + 0.15, 0.42, String(i + 1));
    txt(s, l[0], x + 0.7, y + 0.15, 2.1, 0.42, { size: 14, bold: true, valign: "middle" });
    txt(s, l[1], x + 0.15, y + 0.7, 2.6, 0.95, { size: 13 });
  });

  // 21 Conclusion (dark)
  s = pres.addSlide({ masterName: "CLOSING_DARK", sectionTitle: "Close" });
  s.addText("Conclusion and future work", { placeholder: "title" });
  s.addNotes("Arrival data reproduces the nurse only moderately, and a model that copies the nurse ranks outcomes worse than the nurse. A model trained on outcomes ranks them better, and a second-look alert on Level 3 to 5 patients catches about half of the missed critical patients. Future work is a prospective check and testing at a real site.");
  stat(s, C, 0.7, 1.4, 2.75, 1.2, "0.46", "weighted kappa with the nurse", { dark: true, numSize: 32, labelSize: 12 });
  stat(s, C, 3.6, 1.4, 2.75, 1.2, "0.763 to 0.865", "critical AUC, nurse level to model + nurse", { dark: true, numSize: 24, labelSize: 12 });
  stat(s, C, 6.5, 1.4, 2.8, 1.2, "about 52%", "of missed critical patients caught at 12 alerts per 100", { dark: true, numSize: 28, labelSize: 12 });
  txt(s, "Conclusions", 0.7, 2.85, 4.2, 0.35, { size: 18, bold: true, color: "C7CCFB" });
  bullets(s, ["Copying the nurse ranks outcomes worse than the nurse", "Outcome-trained models rank better, best with the nurse's level", "Less under-triage costs more over-triage"], 0.7, 3.3, 4.2, 1.8, { size: 14, gap: 6, color: "FFFFFF" });
  txt(s, "Future work", 5.2, 2.85, 4.1, 0.35, { size: 18, bold: true, color: "C7CCFB" });
  bullets(s, ["Prospective check at a live emergency department", "Better ranking for patients 65 and over", "Study how clinicians use the second-look alert"], 5.2, 3.3, 4.1, 1.8, { size: 14, gap: 6, color: "FFFFFF" });

  // 22 References
  pres.addSection({ title: "References" });
  s = content("References", "References", "These are the only sources cited in the deck, in numeric order.");
  const refs = [
    "[1] S. Levin et al., \"Machine-learning-based electronic triage more accurately differentiates patients with respect to clinical outcomes compared with the Emergency Severity Index,\" Ann. Emerg. Med., vol. 71, no. 5, pp. 565-574, 2018.",
    "[2] Y. Raita et al., \"Emergency department triage prediction of clinical outcomes using machine learning models,\" Crit. Care, vol. 23, art. 64, 2019.",
    "[3] W. S. Hong, A. D. Haimovich, and R. A. Taylor, \"Predicting hospital admission at emergency department triage using machine learning,\" PLoS ONE, vol. 13, no. 7, e0201016, 2018.",
    "[4] J. Kwon et al., \"Validation of deep-learning-based triage and acuity score using a large national dataset,\" PLoS ONE, vol. 13, no. 10, e0205836, 2018.",
    "[5] N. Gilboy et al., Emergency Severity Index (ESI): A Triage Tool for Emergency Department Care, Version 4, Implementation Handbook. AHRQ, 2012.",
    "[6] T. Chen and C. Guestrin, \"XGBoost: A scalable tree boosting system,\" in Proc. ACM SIGKDD, 2016, pp. 785-794.",
    "[7] S. M. Lundberg and S.-I. Lee, \"A unified approach to interpreting model predictions,\" in Proc. NeurIPS, 2017.",
    "[8] A. J. Vickers and E. B. Elkin, \"Decision curve analysis: a novel method for evaluating prediction models,\" Med. Decis. Making, vol. 26, no. 6, pp. 565-574, 2006.",
    "[9] E. W. Steyerberg and F. E. Harrell, \"Prediction models need appropriate internal, internal-external, and external validation,\" J. Clin. Epidemiol., vol. 69, pp. 245-247, 2016.",
    "[10] G. S. Collins et al., \"Transparent reporting of a multivariable prediction model for individual prognosis or diagnosis (TRIPOD),\" Ann. Intern. Med., vol. 162, no. 1, pp. 55-63, 2015.",
    "[11] National Center for Health Statistics, \"National Hospital Ambulatory Medical Care Survey: Emergency Department public-use data files, 2015-2022.\"",
    "[12] C. Elkan, \"The foundations of cost-sensitive learning,\" in Proc. IJCAI, 2001.",
  ];
  s.addText(refs.map((t, i) => ({ text: t, options: { breakLine: i < refs.length - 1, paraSpaceAfter: 3 } })), { x: 0.5, y: 1.15, w: 9, h: 4.05, fontSize: 10, color: "141A3C", valign: "top", margin: 0, isTextBox: true, objectName: "reference list" });

  await finish(pres, OUT);
  console.log("written", OUT);
})();
