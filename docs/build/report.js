// Builds docs/Project_Implementation_Report.docx.  Run:  node report.js
const fs = require("fs");
const D = require("docx");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Footer, PageNumber, AlignmentType,
  WidthType, ShadingType, BorderStyle, HeadingLevel, LevelFormat } = D;
const ROOT = require("path").join(__dirname, "..", "..");
const FIG = ROOT + "/docs/figures/";
const FONT = "Calibri";

function runs(text, o = {}) {
  return text.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(t =>
    t.startsWith("**") ? new TextRun({ text: t.slice(2, -2), bold: true, font: FONT, ...o }) : new TextRun({ text: t, font: FONT, ...o }));
}
const P = (t, o = {}) => new Paragraph({ children: runs(t), spacing: { after: 120, line: 264 }, alignment: AlignmentType.LEFT, ...o });
const H1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const B = t => new Paragraph({ children: runs(t), numbering: { reference: "bul", level: 0 }, spacing: { after: 60, line: 264 } });
const CAP = (t, keep) => new Paragraph({ children: runs(t, { size: 20, italics: true }), spacing: { before: 60, after: 160 }, keepNext: !!keep });
const TCAP = t => new Paragraph({ children: runs(t, { size: 20, italics: true }), spacing: { before: 120, after: 80 }, keepNext: true });

let tn = 0, fn = 0;
function table(caption, widths, header, rows, o = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const bd = { style: BorderStyle.SINGLE, size: 4, color: "BBBBBB" };
  const borders = { top: bd, bottom: bd, left: bd, right: bd };
  const keepAll = rows.length <= 9;
  const cell = (t, w, hdr, i, last) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders,
    shading: hdr ? { fill: "E3E8F2", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({ children: runs(String(t), { size: o.size || 18, bold: hdr }), keepNext: !!hdr || (keepAll && !last),
      alignment: (o.left || i === 0 || (o.leftCols || []).includes(i)) ? AlignmentType.LEFT : AlignmentType.CENTER })],
  });
  tn++;
  return [TCAP(`Table ${tn}. ${caption}`),
    new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths,
      rows: [new TableRow({ tableHeader: true, cantSplit: true, children: header.map((h, i) => cell(h, widths[i], true, i)) }),
        ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i], false, i, ri === rows.length - 1)) }))] }),
    new Paragraph({ children: [], spacing: { after: 120 } })];
}
const sizeOf = f => { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };
function fig(file, wpx, caption) {
  const [w, h] = sizeOf(FIG + file + ".png");
  fn++;
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 40 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(FIG + file + ".png"), transformation: { width: wpx, height: Math.round(wpx * h / w) },
      altText: { title: file, description: caption, name: file } })] }),
    CAP(`Figure ${fn}. ${caption}`)];
}

const c = [];
// ---------------- title block
c.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [new TextRun({ text: "Emergency Triage Priority Prediction using Machine Learning", font: FONT, size: 40, bold: true })] }));
c.push(new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: "Project implementation report: what was built, how, and why each choice was made", font: FONT, size: 24, color: "444444" })] }));
for (const l of ["Author: [Author name]", "Roll number: [Roll number]", "Guide: [Guide name]", "Department: [Department]", "Institute: [Institute]"])
  c.push(new Paragraph({ spacing: { after: 20 }, children: runs(l) }));
c.push(new Paragraph({ spacing: { before: 120, after: 160 }, border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: "3D5AF1", space: 4 } }, children: runs("M.Tech project. Data: CDC National Hospital Ambulatory Medical Care Survey (NHAMCS), Emergency Department public-use files, 2015 to 2022.", { size: 20, color: "444444" }) }));

// ---------------- 1 Overview
c.push(H1("1 Overview"));
c.push(P("When a patient arrives at an emergency department (ED), a triage nurse decides how urgently the patient must be seen. The decision uses a five-level scale: 1 Immediate, 2 Emergent, 3 Urgent, 4 Semi-urgent, 5 Non-urgent. It is made in minutes, and it differs from nurse to nurse and from hospital to hospital. This project asks two questions about it, using only information available at arrival."));
c.push(B("**Question 1.** How closely can a model reproduce the nurse's triage level?"));
c.push(B("**Question 2.** Can a model predict what happens to the patient (a critical outcome, or admission to hospital) better than the nurse's triage level does?"));
c.push(P("The answers are not symmetric. Arrival data reproduces the nurse's level only moderately. A model that copies the nurse also copies the nurse's blind spots and ranks outcomes worse than the nurse does. A model trained directly on outcomes ranks them clearly better, and best when it is also given the nurse's level. The tool built from this finding is a decision-support aid that shows a risk and a \"second look\" alert. It does not replace the nurse, and it is a research prototype, not a clinical device."));
c.push(...table("Summary of the project.", [2000, 7026], ["Item", "Value"], [
  ["Data", "NHAMCS ED public-use files 2015 to 2022: 144,101 visits, of which 99,241 have a recorded 5-level triage level"],
  ["Split", "Development 2015 to 2021 (128,076 visits; 89,034 with a triage level). Test 2022 (16,025 visits; 10,207 with a triage level; 147 hospitals), used once"],
  ["Task 1", "Reproduce the triage level. Logistic Regression (linear), Random Forest (bagging), XGBoost (boosting) and a neural network (MLP), each tuned by grid search, plus a stacking model that combines the four, against an always-Level-3 baseline"],
  ["Task 2", "Predict critical outcome and hospital admission with XGBoost trained on all visits, with or without the triage level as an input"],
  ["Validation", "Hospital-held-out cross-validation, a later test year, hospital-cluster bootstrap intervals, leave-one-region-out, survey-weighted national estimates, calibration, decision curve, fairness by group, ablation, feature attribution (SHAP), conformal sets, and a test of class-imbalance methods (SMOTE, class weights)"],
  ["Deliverables", "Python package (triage/), result tables and figures, 15 unit tests, and a browser app (\"Triage Desk\") that runs the exported models on the user's device"],
], { left: true }));
c.push(...fig("fig_study_design", 290, "Study design. Task 1 uses visits with a recorded triage level. Task 2 uses all visits."));
c.push(...table("Pipeline at a glance. Each module reads the output of the one before it.", [2000, 7026], ["Module", "What it does"], [
  ["triage/data.py", "Downloads the eight yearly CDC files, keeps the columns used, pools them into one file"],
  ["triage/features.py", "Decodes the survey codes, builds the model inputs, the triage label and the two outcomes"],
  ["triage/modeling.py", "Model pipelines, decision rule, metrics, hospital-cluster and survey bootstraps, conformal sets"],
  ["triage/train.py", "Task 1: tune the four models by grid search, add a stacking model, choose the cost weight, test once on 2022"],
  ["triage/outcomes.py", "Task 2: critical-outcome and admission models, recalibration on the latest two years"],
  ["triage/analysis.py", "All validation: cohort, 2022 results, calibration, alert, fairness, robustness; writes report.md"],
  ["triage/experiments.py", "Ideas tested on development data, adopted or not"],
  ["triage/figures.py", "Draws the figures from the result tables"],
  ["triage/export_ui.py", "Exports the fitted models as JSON for the browser app, with a parity file"],
  ["ui/, tests/", "Browser app (HTML and JavaScript); unit tests in Python and two Node tests"],
], { left: true }));

// ---------------- 2 Data
c.push(H1("2 Data"));
c.push(H2("2.1 Source and cohort"));
c.push(P("NHAMCS is a yearly US survey run by the CDC. Trained staff abstract a sample of ED visits from the hospital chart. Each visit also carries a survey weight, so that it stands for a number of visits nationwide. The files for 2015 to 2022 hold 144,101 visits. The test year is 2022. Everything earlier is development data."));
c.push(...table("Visits by year (cohort_by_year.csv). Rates are percentages of all visits in the year, except Level 3, which is a percentage of visits with a triage level.", [1150, 1100, 1250, 1350, 1250, 1350, 1576],
  ["Year", "Visits", "With level", "With level %", "Level 3 %", "Critical %", "Admitted %"], [
  ["2015", "21,061", "15,093", "71.7", "43.8", "2.1", "10.5"], ["2016", "19,467", "13,814", "71.0", "47.2", "2.3", "10.0"],
  ["2017", "16,709", "12,210", "73.1", "47.2", "2.4", "11.6"], ["2018", "20,291", "14,203", "70.0", "49.0", "2.8", "13.7"],
  ["2019", "19,481", "13,595", "69.8", "50.6", "2.5", "12.6"], ["2020", "14,860", "9,624", "64.8", "51.6", "4.1", "14.9"],
  ["2021", "16,207", "10,495", "64.8", "51.7", "3.2", "14.5"], ["2022 (test)", "16,025", "10,207", "63.7", "52.3", "3.7", "14.5"]]));
c.push(P("Two things change over the years. The share of Level 3 visits grows from 43.8% to 52.3%, and critical outcomes and admissions become more common. This drift matters for calibration (section 5.3)."));
c.push(H2("2.2 Visits without a triage level"));
c.push(P("The triage level field (IMMEDR) holds a real level only for codes 1 to 5. Four other codes carry no level: blank (-9, 4,780 visits), unknown (-8, 29,823), no triage (0, 3,796) and hospital does not triage (7, 6,461). Together these are 44,860 visits, about 31% of the data. They are not a random sample. Critical outcomes are 4.2% where the field is blank, 1.5% where the hospital does not triage and 2.8% where a level is recorded. Admission is 9.1% to 14.6% in the groups without a level and 12.5% with a level."));
c.push(P("Task 1 needs the nurse's level as its label, so it uses only the 99,241 visits that have one. Task 2 needs only the outcome, which is recorded for every visit, so it trains on all development visits. This also makes use of the hospitals that do not triage in this way."));
c.push(H2("2.3 Decoding the survey codes"));
c.push(P("The CDC stores missing and special values as numbers. Reading them as real values would corrupt the inputs, so features.py applies the rules from the NHAMCS documentation."));
c.push(B("**-9 (blank)** becomes a missing value. **-8 (unknown)** and **-7 (not applicable)** are kept as their own categories for categorical fields and are never filled in."));
c.push(B("**998 in pulse or diastolic pressure** means measured by Doppler or palpation, with no number. It becomes missing, plus a 0/1 flag."));
c.push(B("**Temperature is stored multiplied by 10** (982 means 98.2 F), so 998 in temperature is a valid 99.8 F and is not a code."));
c.push(B("Vital signs outside a plausible range are treated as entry errors and become missing. Age 0 means under one year and is valid. Pain score 0 is valid, and -8 means the patient could not rate pain."));
c.push(B("If the medical-history item was left entirely blank (NOCHRON = 2), every history field is unknown. It is not read as \"no conditions\"."));
c.push(H2("2.4 Inputs, and what was left out"));
c.push(P("The model sees 52 inputs, all known at or near arrival: age, sex, arrival hour and weekday, mode of arrival (ambulance, transfer), residence, whether the patient was seen in the last 72 hours, episode of care, temperature, pulse, breathing rate, blood pressure, oxygen saturation, pain score, the first two reasons for visit as codes, the first three as words, and 22 medical-history items. Derived inputs are the shock index (pulse divided by systolic pressure), a count of missing vital signs, a count of reasons and of conditions, and three age-adjusted \"danger zone\" flags (heart rate, breathing rate, oxygen saturation) that follow the Emergency Severity Index handbook limits, which differ for infants, toddlers and older children."));
c.push(P("These were deliberately excluded:"));
c.push(B("**Payment type and race or ethnicity.** They must not influence triage. They are kept in the data only to audit fairness (section 5.6)."));
c.push(B("**Injury within 72 hours.** The survey derives its skip pattern from the diagnoses, so it can leak information from later in the visit."));
c.push(B("**Diagnoses, tests, medicines and outcomes.** They are only known after triage. Outcomes are used only as the target of Task 2 and to judge predictions."));
c.push(P("One caveat remains. The survey abstracts medical history from the whole chart, so a condition first found during the visit could appear. Results are therefore also reported without the history inputs."));

// ---------------- 3 Design choices
c.push(H1("3 Design choices and why"));
c.push(P("The design was fixed before the 2022 results were looked at. Table 4 lists each choice. Numbers quoted here come from the result tables in section 5."));
c.push(...table("Design choices.", [2000, 3600, 3426], ["Choice", "What was done", "Why"], [
  ["Arrival-only inputs", "Only fields known at triage (section 2.4)", "A tool used at triage cannot depend on what happens later. It also stops the model learning from diagnoses or outcomes"],
  ["Temporal split", "Train 2015 to 2021, test on 2022 once", "A real tool predicts future patients. A random split would let the model see the same years it is tested on"],
  ["Hospitals held out", "Cross-validation keeps every visit of a hospital in the same fold (StratifiedGroupKFold, 5 folds). A hospital is identified by year and code", "Visits in one hospital share nurses and habits. With random folds the model partly learns the hospital. Log loss is 0.962 with random folds and 0.971 with hospitals held out, and weighted kappa is 0.461 against 0.455 (fold_comparison.csv), so random folds flatter the result"],
  ["Log loss for selection", "The model with the lowest cross-validated log loss is chosen", "Log loss is a proper score: it rewards honest probabilities. Accuracy and F1 depend on one chosen level and ignore how confident the model is"],
  ["Grid search", "Each model's settings are chosen by grid search: every combination in a small grid is scored by 5-fold cross-validation with hospitals held out (section 4.3)", "The settings are picked on development data only, by the same proper score, so the 2022 test year plays no part in tuning"],
  ["Bagging, boosting and stacking compared", "Random Forest (bagging), XGBoost (boosting), Logistic Regression, an MLP and a stacking model are compared. Stacking is a logistic regression trained on the four tuned models' out-of-fold probabilities (hospital folds)", "It shows whether combining models beats the best single one. Stacking is best by a small margin, but XGBoost is deployed because the browser app runs tree models and the gain is small (section 5.1)"],
  ["No class weights or SMOTE, plus a decision rule", "Models are trained on the natural class mix. A separate cost-sensitive rule picks the level. Its under-triage weight is the lowest one that keeps over-triage within 35% on development data. SMOTE and class weights were tested and not adopted (section 6.2)", "Class weights distort probabilities, and SMOTE worsens log loss and calibration while raising Level 1 recall by only about a point. Keeping the probabilities honest and moving the trade-off into an explicit rule makes the trade-off visible and adjustable. The 35% limit is the upper bound that the American College of Surgeons accepts for trauma triage"],
  ["Sparse matrix that keeps real zeros", "Tree models get a sparse matrix in which every numeric cell is stored", "It is about 2.5 times faster to fit. XGBoost reads an empty cell of a sparse matrix as missing, so zeros such as age 0 and pain 0 must be stored explicitly. A unit test checks this"],
  ["Reason-name words", "The names of the first three reasons for visit become one 0/1 column per word", "The survey has no free text. Rare complaint codes are pooled, but the words (\"pain\", \"chest\", \"injury\") are shared with common codes. Kept after a test (section 6)"],
  ["Outcome models on all visits", "Task 2 trains on all 128,076 development visits", "No nurse label is needed, so 31% more data is usable. Trained only on visits with a triage level, the critical AUC is 0.844 against 0.846"],
  ["Two-year recalibration", "Risks are rescaled on the two latest development years (logistic slope and intercept, ranking unchanged)", "Outcome rates drift. It brought the 2022 critical observed/expected ratio from 1.231 to 1.057 (section 5.3)"],
  ["Cluster bootstrap", "Intervals resample whole hospitals, 1,000 times. National estimates also resample survey sampling units within strata", "Resampling single visits would give intervals that are too narrow, because visits in a hospital are correlated"],
  ["Pinned environment and tests", "requirements.txt pins every package. 15 unit tests, 2 Node tests", "A reader must be able to reproduce the numbers, and the browser maths must equal the Python maths"],
], { left: true, leftCols: [1, 2], size: 17 }));

// ---------------- 4 Implementation
c.push(H1("4 Implementation"));
c.push(H2("4.1 Python package"));
c.push(P("**data.py** downloads the eight yearly SAS files from the CDC site, keeps the roughly 60 columns the study uses (including outcome and survey-design columns), and writes one compressed file. The reason-for-visit names are read once from the CDC codebook and cached in rfv_names.json."));
c.push(P("**features.py** holds all decoding and feature rules in one place. It also defines the two outcomes. A **critical outcome** is admission to a critical care unit, operating room or cardiac catheterization lab, or death in the ED or hospital. **Admission** is admission to the hospital, to its observation unit, or transfer to another hospital."));
c.push(P("**modeling.py** builds each model as one pipeline, so every preprocessing step is fitted on training folds only. Numbers get median filling plus a 0/1 missing flag. Categories are one-hot encoded, and codes seen fewer than 50 times are pooled. Words are counted as 0/1 columns for words in at least 0.2% of training visits. Logistic Regression and the MLP get a scaled dense matrix; the tree models get the sparse one. The file also holds the metrics: log loss, the ranked probability score (a proper score for ordered classes), expected calibration error (ECE, the gap between confidence and accuracy), weighted kappa (agreement that penalises a miss by many levels more than by one), macro F1, under- and over-triage, and the two bootstraps."));
c.push(P("**train.py** tunes small grids for each model by grid search with 5-fold hospital-held-out cross-validation (section 4.3), selects by log loss, then fits on all development visits and tests on 2022. It also fits the stacking model on the four tuned models' out-of-fold probabilities. **outcomes.py** does the same for the two outcomes, with Logistic Regression only as a reference, and recalibrates on the two latest development years. **analysis.py** produces every table in section 5 and writes report.md. **experiments.py** holds the ideas of section 6, including the class-imbalance test. **figures.py** draws the figures from the saved tables, so no number is typed by hand."));
c.push(P("**Under-triage** means the model's level is less urgent than the nurse's. **Over-triage** means it is more urgent. The cost-sensitive rule chooses, for each visit, the level with the lowest expected cost under the model's probabilities. The cost is the distance in levels, and an under-triage step costs w times an over-triage step. The weight w was chosen from a sweep of nine values on development predictions (Figure 2)."));
c.push(...fig("fig_cost_tradeoff", 270, "Cost weight sweep on development data. Over-triage passes the 35% limit (dotted line) between weights 2 and 2.5, so the weight is 2 (dashed line)."));
c.push(H2("4.2 Browser app (Triage Desk)"));
c.push(P("export_ui.py flattens each fitted XGBoost model into arrays (feature index, threshold, child index) and writes ui/model.json. The models are fitted on the development years only, so the 2022 results describe exactly what the app runs. The app is plain HTML and JavaScript. It sends nothing to a server."));
c.push(P("The user enters a patient in a five-step wizard (Patient, Vital signs, Reason for visit, History, Review) and then sees the result: a suggested triage level, the two risks, and which inputs moved them. The Review step takes the nurse's level, which switches on the second-look alert. Other pages show the study results (Performance), the alert in detail (Alert) and the method and limits (About)."));
c.push(...fig("app_assess", 290, "The Assess page of the Triage Desk app."));
c.push(P("**Keeping the app in step with Python.** The app has its own copy of the decoding rules and the tree walk, so two tests guard it. tests/ui_parity.js runs 200 real 2022 visits through the JavaScript and compares the triage probabilities, both risks and the alert risk with the values Python produced; the largest difference is 1.6e-6 and the test fails above 1e-4. It also checks that the \"why\" breakdown adds up to the risk it explains. tests/ui_wizard.js tests the wizard logic with no browser: answers to model input (for example 37.1 C becomes 988), blocked steps, missing values, and the alert for a sick and a well patient. Both pass on the current files."));

c.push(H2("4.3 Grid search for hyperparameter tuning"));
c.push(P("Every model is tuned by **grid search**: a small set of settings is listed for each model, every combination is fitted and scored by 5-fold cross-validation in which whole hospitals are held out, and the combination with the lowest mean log loss is kept. The grids are small on purpose, because the four models give close results and a wider search was tested and did not help (section 6). Table 5 lists the Task 1 grid with its cross-validated log loss (tuning.csv), and Table 6 the Task 2 grid (outcome_tuning.csv). The lowest value for each model, which is the one used, is marked with an asterisk."));
c.push(...table("Task 1 grid search: cross-validated log loss on development data, hospitals held out (tuning.csv). SD is the standard deviation across the five folds.", [2600, 3100, 1700, 1626],
  ["Model", "Setting", "CV log loss", "SD"], [
  ["Logistic Regression", "C = 0.1 *", "0.9828", "0.0312"], ["Logistic Regression", "C = 1.0", "0.9871", "0.0335"],
  ["Random Forest", "min_samples_leaf = 5 *", "0.9851", "0.0248"], ["Random Forest", "min_samples_leaf = 20", "0.9991", "0.0227"],
  ["XGBoost", "max_depth 4, learning_rate 0.05", "0.9790", "0.0265"], ["XGBoost", "max_depth 4, learning_rate 0.1 *", "0.9715", "0.0294"],
  ["XGBoost", "max_depth 6, learning_rate 0.05", "0.9717", "0.0289"], ["XGBoost", "max_depth 6, learning_rate 0.1", "0.9716", "0.0316"],
  ["Neural network (MLP)", "alpha = 0.0001 *", "0.9829", "0.0333"], ["Neural network (MLP)", "alpha = 0.01", "0.9831", "0.0325"]], { left: true, leftCols: [1], size: 17 }));
c.push(...table("Task 2 grid search: cross-validated log loss of the outcome models (outcome_tuning.csv). Logistic Regression has one setting and serves as a reference.", [1700, 2000, 2900, 1300, 1126],
  ["Outcome", "Model", "Setting", "CV log loss", "SD"], [
  ["Critical", "Logistic Regression", "C = 0.1", "0.0961", "0.0023"],
  ["Critical", "XGBoost", "max_depth 4, learning_rate 0.05 *", "0.0944", "0.0025"],
  ["Critical", "XGBoost", "max_depth 4, learning_rate 0.1", "0.0946", "0.0026"],
  ["Critical", "XGBoost", "max_depth 6, learning_rate 0.05", "0.0944", "0.0027"],
  ["Critical", "XGBoost", "max_depth 6, learning_rate 0.1", "0.0962", "0.0029"],
  ["Admitted", "Logistic Regression", "C = 0.1", "0.2804", "0.0066"],
  ["Admitted", "XGBoost", "max_depth 4, learning_rate 0.05", "0.2755", "0.0066"],
  ["Admitted", "XGBoost", "max_depth 4, learning_rate 0.1", "0.2724", "0.0063"],
  ["Admitted", "XGBoost", "max_depth 6, learning_rate 0.05", "0.2723", "0.0063"],
  ["Admitted", "XGBoost", "max_depth 6, learning_rate 0.1 *", "0.2721", "0.0060"]], { left: true, leftCols: [1, 2], size: 17 }));

// ---------------- 5 Results
c.push(H1("5 Results"));
c.push(P("All results are on the 2022 test year unless stated. Intervals are 95% hospital-cluster bootstrap intervals. Rates are shares of visits."));
c.push(H2("5.1 Task 1: reproducing the nurse's level"));
c.push(...table("Task 1 on the 2022 test set (model_comparison.csv). High-acuity sensitivity is the share of nurse Level 1-2 patients the model also puts at Level 1-2.", [2250, 1000, 750, 850, 800, 850, 800, 1726],
  ["Model and decision", "Family", "Log loss", "Weighted kappa", "Macro F1", "Under-triage", "Over-triage", "High-acuity sensitivity"], [
  ["Always Level 3 (baseline)", "-", "1.161", "0.000", "0.137", "17.0%", "30.7%", "0.0%"],
  ["Logistic Regression", "linear", "0.934", "0.462", "0.375", "22.9%", "16.1%", "25.7%"],
  ["Random Forest", "bagging", "0.943", "0.424", "0.341", "23.9%", "15.6%", "17.5%"],
  ["XGBoost (deployed)", "boosting", "0.924", "0.460", "0.383", "22.9%", "16.0%", "26.5%"],
  ["Neural network (MLP)", "neural network", "0.937", "0.460", "0.379", "22.9%", "16.3%", "26.1%"],
  ["Stacking (all four models)", "stacking", "0.918", "0.478", "0.394", "23.0%", "15.4%", "27.7%"],
  ["XGBoost, cost-sensitive (weight 2)", "boosting", "0.924", "0.414", "0.357", "13.2%", "27.9%", "44.4%"]], { size: 17 }));
c.push(P("Among the four single models XGBoost has the lowest cross-validated log loss (0.971 against 0.983 for Logistic Regression and the MLP, and 0.985 for Random Forest), and the lowest test log loss (0.924). Its weighted kappa is 0.460 (0.433 to 0.487). The four single models are close to each other on kappa. The gain over the baseline is real but the agreement is moderate: roughly 61% of visits get the nurse's exact level. The always-Level-3 baseline has lower under-triage (17.0%) than the models at their most likely level, because 17% of visits are nurse Level 1-2 and the baseline never calls them less urgent than Level 3 would be. It is useless for high-acuity patients, though, since it finds none."));
c.push(P("**Bagging, boosting and stacking.** The table groups the models by family: Random Forest is bagging, XGBoost is boosting, and the stacking model combines all four. Stacking is a logistic regression trained on the log-probabilities of the four tuned models, using their out-of-fold predictions with hospitals held out, so it never sees a prediction made on the visits it learned from. It is the best row on agreement and on probability quality: cross-validated log loss 0.966 (XGBoost 0.971), test log loss 0.918 (0.924) and weighted kappa 0.478 (0.450 to 0.506) against 0.460 (0.433 to 0.487). The margin is modest and the intervals overlap. Boosting is the best single family on log loss, and bagging is the weakest of the three on kappa (0.424). **XGBoost remains the one model that is deployed in the browser app and used for the later analyses.** The app runs tree models in the browser, and the gain from stacking is small."));
c.push(P("Level 1 is hard. The most likely level recovers only 12.2% of the 139 nurse Level 1 patients. As a ranking, though, the probabilities do better: the area under the ROC curve (AUC, the chance that a random patient from the high-acuity group is ranked above a random other patient) is 0.816 (0.766 to 0.871) for Level 1 against the rest and 0.821 (0.803 to 0.838) for Levels 1-2 against the rest."));
c.push(P("**The under-triage trade.** The cost-sensitive rule cuts under-triage from 22.9% to 13.2% (a change of -9.7 points, interval -10.5 to -8.9) and raises high-acuity sensitivity from 26.5% to 44.4% (+17.9 points, 16.1 to 19.8). The price is more over-triage, 16.0% to 27.9% (+11.9 points, 10.9 to 12.9), and lower kappa (-0.046) and macro F1 (-0.026). It is a trade, not a free gain. The survey-weighted national figures are similar (under-triage 12.8%, over-triage 28.4%, kappa 0.486 for the most likely level)."));
c.push(P("**Calibration.** A model is calibrated when a predicted probability matches the observed frequency. ECE is 0.009 on development predictions and 0.014 on 2022. For each level the mean predicted probability is close to the observed frequency in 2022: Level 1 0.014 against 0.014, Level 2 0.145 against 0.156, Level 3 0.501 against 0.523, Level 4 0.294 against 0.277, Level 5 0.046 against 0.030. Class-conditional conformal prediction sets (sets of levels that contain the nurse's level with a chosen coverage) reach their targets (91.1% for a 90% target) but contain 3.54 of the 5 levels on average, and only 2.8% are a single level. The arrival data is not specific enough for narrow sets."));

c.push(H2("5.2 Task 2: ranking critical outcomes and admissions"));
c.push(P("Here the AUC measures how well a score ranks patients who had the outcome above those who did not. 2022 has 415 critical outcomes and 1,510 admissions among visits with a triage level. The nurse's level is used as a score, with lower level meaning higher risk."));
c.push(...table("Ranking of outcomes, 2022 visits with a triage level (outcome_auc in report.md). Differences are against the nurse's level.", [3500, 1650, 1000, 1650, 1226],
  ["Score", "Critical AUC (95% interval)", "Difference", "Admission AUC (95% interval)", "Difference"], [
  ["Nurse triage level", "0.763 (0.738 to 0.791)", "-", "0.730 (0.715 to 0.745)", "-"],
  ["Model copying the nurse, predicted level", "0.699 (0.678 to 0.721)", "-0.064", "0.681 (0.669 to 0.693)", "-0.048"],
  ["Model copying the nurse, expected level", "0.798 (0.777 to 0.820)", "+0.036", "0.790 (0.777 to 0.804)", "+0.061"],
  ["Outcome model, no medical history", "0.830 (0.806 to 0.854)", "+0.067", "0.833 (0.821 to 0.846)", "+0.103"],
  ["Outcome model, visits with a level only", "0.844 (0.823 to 0.867)", "+0.081", "0.844 (0.832 to 0.857)", "+0.114"],
  ["Outcome model", "0.846 (0.826 to 0.869)", "+0.084", "0.845 (0.833 to 0.858)", "+0.115"],
  ["Outcome model + nurse level", "0.865 (0.844 to 0.886)", "+0.102", "0.857 (0.845 to 0.868)", "+0.127"]], { size: 17 }));
c.push(P("The model that copies the nurse ranks outcomes worse than the nurse (-0.064 critical, -0.048 admission, both intervals exclude zero). Using its expected level, a continuous value that keeps the probabilities, it recovers a small advantage (+0.036 and +0.061). The outcome model, which learns from what happened instead of from the nurse's label, ranks clearly better (+0.084 and +0.115). Adding the nurse's level improves it further (+0.102 and +0.127), so the nurse's judgement carries information that arrival data does not. On all 2022 visits (600 critical, 2,320 admitted) the outcome model has AUC 0.855 and 0.839. Removing medical history lowers critical AUC to 0.830, which shows the history inputs do help."));
c.push(...fig("fig_outcome_ranking", 420, "Ranking of critical outcome and admission by four scores. Bars show AUC with 95% intervals."));
c.push(P("**Outcome-based under-triage.** Of the 415 critical patients, 185 (44.6%, interval 38.2% to 51.1%) were given Level 3-5 by the nurse. The model copying the nurse puts 71.6% of them at Level 3-5, and its cost-sensitive version 55.4%. For admission the figures are 57.4% (nurse), 78.9% and 63.0%. Copying the nurse's level makes the missed-patient problem worse."));
c.push(H2("5.3 Calibration and recalibration of the outcome models"));
c.push(P("Outcome risks are only useful if their size is right. Observed/expected is the ratio of observed to predicted event rate (1.0 is perfect). The calibration slope is 1 when the predicted risks are neither too extreme nor too moderate."));
c.push(...table("Outcome model calibration on all 2022 visits (16,025).", [1700, 1100, 1100, 1250, 1350, 1250, 1276],
  ["Outcome", "Observed rate", "Mean predicted", "Obs/exp before", "Obs/exp after", "Slope", "Brier score"], [
  ["Critical", "3.7%", "3.5%", "1.231", "1.057", "0.975", "0.031"], ["Admitted", "14.5%", "14.4%", "1.058", "1.005", "0.975", "0.093"]]));
c.push(P("Recalibration on the two latest development years moves critical-outcome observed/expected from 1.231 to 1.057 and admission from 1.058 to 1.005. Some drift remains for critical outcomes, because their rate rose in 2020 (4.1%) and stayed above earlier years."));
c.push(H2("5.4 Decision curve"));
c.push(P("A decision curve asks whether acting on a score does more good than harm. Net benefit is the number of patients correctly flagged minus the false alarms, weighted by the risk threshold at which one would act. Higher is better, and \"flag everyone\" is the reference."));
c.push(...table("Net benefit per 1,000 patients for the critical outcome, 2022.", [2300, 1400, 1300, 1300, 1300, 1426],
  ["Act when risk is at least", "Flag everyone", "Nurse Level 1-2", "Nurse Level 1-3", "Outcome model", "Outcome model + nurse"], [
  ["2%", "21.1", "19.5", "25.8", "29.4", "29.3"], ["5%", "-9.8", "14.8", "4.8", "17.9", "19.8"],
  ["10%", "-65.9", "6.2", "-33.5", "10.8", "11.4"], ["20%", "-199.2", "-14.3", "-124.3", "4.8", "6.6"]]));
c.push(P("At every threshold the outcome models give the highest net benefit. At 20% only they stay above zero. At 2% the nurse-plus-model score is level with the model alone (29.3 against 29.4)."));
c.push(H2("5.5 The second-look alert"));
c.push(P("Because the nurse's level and the outcome model carry different information, the app offers a **second-look alert**. It applies only to patients the nurse placed at Level 3 to 5. It fires when the critical-outcome risk (outcome model plus the nurse's level) is above a cut-off. The cut-off is fixed on development data so that a planned share (5%, 10% or 20%) of Level 3-5 patients would be flagged."));
c.push(...table("Second-look alert on 2022 patients at Level 3-5 (185 of the 415 critical patients are among them).", [1300, 1200, 1900, 1900, 1400, 1326],
  ["Planned rate", "Cut-off", "Alerts per 100 patients", "Critical patients caught", "Alerts that are critical", "Alerts per critical found"], [
  ["5%", "6.1%", "6.0 (5.1 to 6.8)", "33.5% (24.4 to 43.1)", "12.2%", "8.2"],
  ["10%", "4.0%", "12.1 (10.9 to 13.2)", "52.4% (43.6 to 61.1)", "9.5%", "10.6"],
  ["20%", "2.3%", "24.0 (22.1 to 25.9)", "74.6% (66.1 to 81.9)", "6.8%", "14.8"]], { size: 17 }));
c.push(P("At the 10% setting the alert catches about half of the critical patients the nurse placed at Level 3-5, at the cost of about ten alerts for each critical patient found. The alert is not evenly spread across ages: with one cut-off, it fires for 2.2 per 100 under 18 and 36.2 per 100 aged 65 and over, and catches 28.6% and 69.6% of critical patients in those groups. Age-specific cut-offs did worse. Giving every age group the same alert rate catches 42.2% instead of 52.4% (change -10.3 points, interval -17.9 to -3.0). Capping the 65-and-over group at 20 alerts per 100 catches 43.8% (-8.6 points). The single cut-off was kept."));
c.push(...fig("fig_alert", 370, "Alert trade-off (left) and the 10% alert by age group (right)."));
c.push(P("The alert also sorts the patients the nurse put at Level 3. Split by the admission model's risk, the lowest third has 3.5% admitted and 0.6% critical, and the highest third has 31.3% admitted and 7.2% critical."));
c.push(H2("5.6 What drives the predictions"));
c.push(P("**Ablation** removes one input group at a time and re-evaluates with hospitals held out (development set). The reason for visit matters most. Removing it raises log loss from 0.971 to 1.093 and drops kappa from 0.455 to 0.261. Vital signs and pain matter less (0.983 and 0.436), then arrival mode (0.978), the reason words (0.978), age (0.976) and medical history (0.974). The age-adjusted danger flags add nothing measurable (0.971), because the model can learn the age limits from age and the raw vital signs."));
c.push(...fig("fig_ablation", 300, "Ablation: loss of weighted kappa (cross-validated, hospitals held out) when one input group is removed."));
c.push(P("**Attribution with SHAP.** SHAP (SHapley Additive exPlanations) assigns each input a share of every prediction. The mean absolute SHAP value (a measure of how much an input moves a prediction) on 3,000 visits from 2022 gives the same picture. The reason-for-visit words account for 31.0% of total attribution for the triage level, 20.0% for the critical outcome and 24.9% for admission. For the critical outcome the next inputs are arrival by ambulance (12.3%) and age (11.7%). For the triage level the reason code (RFV1_3D) takes 10.6%. The model mostly learns what the patient came for, and then how they arrived."));
c.push(...fig("fig_shap_summary", 300, "SHAP summary plot for the critical-outcome model, 3,000 visits from 2022. Each dot is one visit: its position is the SHAP value (how far the input moves the predicted risk) and its colour is the value of the input."));
c.push(H2("5.7 Robustness"));
c.push(P("**Year by year.** Models trained on all years before the test year were tested on 2018 to 2022 (risks as trained, before recalibration). Weighted kappa stays between 0.427 and 0.471, critical AUC between 0.851 and 0.870, and admission AUC between 0.839 and 0.850. Calibration moves more: the critical observed/expected ratio reaches 1.341 in 2020, the year the rate of critical outcomes rose."));
c.push(...table("Leave one US region out (trained without the region, tested on it in 2022).", [1400, 1000, 1100, 1300, 1500, 1300, 1426],
  ["Held-out region", "Visits", "Weighted kappa", "Critical AUC", "Critical AUC, all regions", "Admission AUC", "Admission AUC, all regions"], [
  ["Northeast", "3,459", "0.487", "0.796", "0.813", "0.819", "0.822"], ["Midwest", "4,512", "0.443", "0.852", "0.852", "0.841", "0.844"],
  ["South", "4,124", "0.443", "0.883", "0.887", "0.837", "0.841"], ["West", "3,930", "0.461", "0.835", "0.844", "0.841", "0.845"]], { size: 17 }));
c.push(P("**Region held out.** Dropping a whole region lowers AUC by at most 0.017, so the models do not depend on where the training hospitals are. Calibration varies: Midwest critical observed/expected is 1.775, and Northeast 0.916. **Pooling years.** Training on 2021 alone gives log loss 0.957 and ECE 0.034 on 2022. Adding years improves both (0.925 and 0.014 for 2019 to 2021). The best result is 0.923 for 2017 to 2021, practically the same as all years (0.924)."));
c.push(P("**National estimates.** Weighting by the survey design gives a national critical AUC of 0.862 (0.844 to 0.880) for the outcome model, 0.762 (0.733 to 0.792) for the nurse's level and 0.875 (0.854 to 0.895) for both together. National weighted kappa is 0.486 (0.456 to 0.514), cost-sensitive under-triage is 12.8% (11.3% to 14.5%) and the national critical share is 3.6% (2.8% to 4.5%). The sample results hold nationally."));
c.push(H2("5.8 Fairness by group"));
c.push(P("Triage columns use the cost-sensitive level; outcome columns use the outcome model. Race or ethnicity and payer are not inputs. Small groups give wide uncertainty, so the critical-outcome counts are shown."));
c.push(...table("Results by group, 2022 visits with a triage level.", [2100, 800, 950, 950, 900, 1000, 900, 1426],
  ["Group", "Visits", "Under-triage", "Over-triage", "Critical events", "Critical AUC", "Critical obs/exp", "Admission AUC"], [
  ["All", "10,207", "13.2%", "27.9%", "415", "0.846", "1.124", "0.845"],
  ["Age under 18", "2,046", "15.6%", "29.6%", "29", "0.855", "1.092", "0.828"],
  ["Age 18 to 64", "6,070", "12.3%", "28.8%", "202", "0.843", "1.189", "0.828"],
  ["Age 65 and over", "2,091", "13.6%", "23.9%", "184", "0.768", "1.066", "0.796"],
  ["Female", "5,356", "12.4%", "27.3%", "193", "0.865", "1.092", "0.847"],
  ["Male", "4,851", "14.1%", "28.7%", "222", "0.826", "1.154", "0.842"],
  ["Non-Hispanic White", "5,599", "13.0%", "27.0%", "272", "0.826", "1.231", "0.840"],
  ["Non-Hispanic Black", "2,438", "13.4%", "30.6%", "72", "0.887", "0.879", "0.848"],
  ["Hispanic", "1,741", "13.8%", "28.2%", "43", "0.866", "0.935", "0.849"],
  ["Payer: private", "2,519", "14.2%", "23.8%", "103", "0.831", "1.524", "0.827"],
  ["Payer: Medicare", "2,154", "13.7%", "24.7%", "170", "0.792", "1.030", "0.796"],
  ["Payer: Medicaid/CHIP", "3,950", "12.7%", "30.9%", "94", "0.858", "0.996", "0.841"],
  ["Payer: self-pay", "519", "13.1%", "32.2%", "10", "0.900", "0.922", "0.818"]], { size: 17 }));
c.push(P("Under-triage is similar across groups (12.3% to 15.6% by age, 12.7% to 14.2% by payer). Sensitivity for high-acuity patients differs more, from 31.1% for children to 54.3% for people aged 65 and over, and 30.7% for self-pay patients against 54.0% for Medicare. Ranking is weakest for people aged 65 and over (critical AUC 0.768) and Medicare patients (0.792). The size of the critical risk is underestimated for privately insured patients (observed/expected 1.524) and for the non-Hispanic White group (1.231), and overestimated for non-Hispanic Black patients (0.879). The self-pay group has only 10 critical events, so its figures are unreliable. These gaps need review before any local use."));

// ---------------- 6 Ideas tested
c.push(H1("6 Ideas tested and not adopted, and the two adopted"));
c.push(P("experiments.py tests ideas on development data with hospitals held out, so the 2022 test year does not influence the choice. Two ideas were adopted. Six were not: four because they did not help beyond the noise, and the two class-imbalance methods (SMOTE and class weights, section 6.2) because they damaged the probabilities."));
c.push(H2("6.1 Ideas tested"));
c.push(B("**Adopted: words of the reason names.** With the words, critical AUC is 0.867 against 0.861 without, admission AUC 0.853 against 0.850, and the triage-level log loss 0.971 against 0.978 (kappa 0.455 against 0.442)."));
c.push(B("**Adopted: recalibration on the latest two years.** For 2022 critical observed/expected it gives 1.057, against 1.231 as trained, 1.158 for the latest year alone, 1.181 when recent years are weighted more and 1.161 when training on the latest three years only. Using only the latest year is unstable: for 2021 it moved the ratio to 0.820 against 0.950 for two years."));
c.push(B("**Not adopted: children.** Age-relative inputs (infant age in days, vital signs relative to the age limit) lowered critical AUC in children from 0.865 to 0.856, and a children-only model got 0.829 (admission 0.814, 0.815 and 0.788)."));
c.push(B("**Not adopted: people aged 65 and over.** Extra inputs (pulse pressure, a third reason, region, area type, month) changed critical AUC from 0.803 to between 0.799 and 0.804. A 65-and-over-only model was worse at 0.793. Admission AUC stayed 0.802 or lower."));
c.push(B("**Not adopted: wider tuning.** Slower learning with more trees, and a wider search, gave critical AUC of 0.866 against 0.867 for the settings used, and admission AUC of 0.850 or lower against 0.853."));
c.push(H2("6.2 Class imbalance: SMOTE and class weights"));
c.push(P("Level 1 and Level 2 patients are rare, so a model trained on the natural class mix finds few of them. Two standard remedies were tested against that baseline on development data, with hospitals held out and SMOTE (synthetic minority oversampling) applied to the training folds only (experiment_imbalance.csv): **class weights**, which make rare levels count more in training, and **SMOTE**, which adds synthetic patients of the rare levels. The project's own choice, no rebalancing plus the cost-sensitive rule of section 4.1, is shown for comparison."));
c.push(...table("Class-imbalance methods, development data with hospitals held out (experiment_imbalance.csv).", [2300, 700, 650, 850, 750, 850, 950, 960, 1016],
  ["Approach", "Log loss", "ECE", "Weighted kappa", "Macro F1", "Level 1 recall", "High-acuity sens.", "Under-triage", "Over-triage"], [
  ["No rebalancing, most likely level", "0.9712", "0.0092", "0.4550", "0.3773", "0.1055", "0.2590", "0.2085", "0.1873"],
  ["No rebalancing + cost-sensitive rule x2 (used)", "0.9712", "0.0092", "0.3941", "0.3463", "0.1055", "0.4264", "0.1197", "0.3171"],
  ["Class weights, most likely level", "1.2620", "0.0624", "0.4404", "0.3807", "0.2633", "0.6502", "0.2621", "0.2509"],
  ["SMOTE, most likely level", "0.9938", "0.0253", "0.4443", "0.3833", "0.1158", "0.2435", "0.2122", "0.1904"]], { size: 16 }));
c.push(P("**SMOTE was not adopted.** It raises Level 1 recall by only about one point (0.1055 to 0.1158) while log loss worsens from 0.9712 to 0.9938 and the calibration error nearly triples (0.0092 to 0.0253). High-acuity sensitivity does not improve (0.2590 to 0.2435). **Class weights were not adopted.** They find more Level 1 patients (recall 0.2633) and more high-acuity patients (0.6502), but they damage calibration badly (ECE 0.0624, log loss 1.262) and raise both under-triage (0.2085 to 0.2621) and over-triage (0.1873 to 0.2509). The project instead keeps honest probabilities and applies the cost of under-triage when choosing the level: the cost-sensitive rule reaches high-acuity sensitivity of 0.4264 and under-triage of 0.1197 with the probabilities unchanged."));
c.push(P("SMOTE fits this data poorly for two reasons. First, most inputs are categories (reason for visit, arrival mode, history items), and interpolating between two patients gives a meaningless one, such as a category halfway between two complaints. Second, the alert and the risk scores depend on calibrated probabilities, and oversampling shifts the class mix the model sees, so its probabilities no longer match how often each level occurs."));

// ---------------- 7 How to run
c.push(H1("7 How to run and how results are verified"));
c.push(P("The environment is pinned in requirements.txt (pandas 2.2.3, numpy 1.26.4, scikit-learn 1.5.2, scipy 1.14.1, xgboost 3.1.2, imbalanced-learn 0.12.4, shap 0.46.0, matplotlib 3.9.2, pytest 8.2.2, pypdf 5.4.0). From the project folder:"));
c.push(...table("Commands.", [4300, 4726], ["Command", "What it does"], [
  ["python -m triage", "Runs the whole study in order (about 50 minutes)"],
  ["python -m triage.data", "Downloads and pools the CDC files (about 30 MB)"],
  ["python -m triage.train", "Task 1: tuning, comparison, test; writes model_comparison.csv, tuning.csv, selection.json"],
  ["python -m triage.outcomes", "Task 2: outcome models; writes outcome_tuning.csv, outcome_selection.json"],
  ["python -m triage.analysis", "All validation; writes outputs/analysis/*.csv and report.md"],
  ["python -m triage.experiments", "The ideas of section 6; writes experiment_*.csv"],
  ["python -m triage.figures", "Draws docs/figures/*.png at 300 dpi"],
  ["python -m triage.export_ui", "Writes ui/model.json and ui/parity.json"],
  ["python -m pytest tests", "15 unit tests (decoding, danger-zone limits, metrics, hospital folds, bootstraps, conformal coverage, no forbidden inputs, real zeros kept, unseen codes)"],
  ["node tests/ui_parity.js", "Browser maths equals Python on 200 visits"],
  ["node tests/ui_wizard.js", "Wizard logic and alert, without a browser"]], { left: true, size: 17, leftCols: [1] }));
c.push(P("Unit tests protect rules that are easy to get wrong silently, such as the temperature scale, the zero cells and the hospital folds. The 2022 test year was touched once, after all choices were fixed. Every number in this report comes from the files in outputs/. The 15 Python unit tests and the two Node tests were run on the current files and passed."));

// ---------------- 8 Limitations
c.push(H1("8 Limitations and future work"));
c.push(B("**Missing triage levels.** About 31% of visits have no level, and they differ from the rest (for example, 4.2% critical outcomes where the field is blank). Task 1 learns only from visits that have one. Task 2 uses all visits and is less affected."));
c.push(B("**Hospital habits and Level 1.** Hospitals triage differently, and the survey records only 139 Level 1 patients in 2022 (1.4%). The model finds few of them (12.2%)."));
c.push(B("**History from the whole chart.** Medical history is abstracted from the whole visit record, so a condition found during the visit could appear as if known at arrival. Results are shown with and without it (critical AUC 0.846 against 0.830)."));
c.push(B("**Weakest ranking at 65 and over.** Critical AUC is 0.768 there against 0.843 to 0.855 for younger groups, and the alert fires far more often in this group. Two attempts to fix it (section 6) failed."));
c.push(B("**US survey data.** The files describe US hospitals, and outcome rates drifted over the years (critical observed/expected 1.057 in 2022, 1.341 for 2020 as trained). The models need validation and recalibration on local data before any use elsewhere."));
c.push(B("**No free text or repeated vital signs.** The survey has reason-for-visit codes but no triage note, and only one set of vital signs. A real triage tool would have both."));
c.push(B("**Not a clinical device.** The results are retrospective. No study has shown that the alert improves care. A prospective study with clinicians is the next step."));

const doc = new Document({
  creator: "", title: "Emergency Triage Priority Prediction: Implementation Report",
  styles: { default: { document: { run: { font: FONT, size: 22 } },
    heading1: { run: { font: FONT, size: 30, bold: true, color: "1F2D5C" }, paragraph: { spacing: { before: 300, after: 120 }, keepNext: true, outlineLevel: 0 } },
    heading2: { run: { font: FONT, size: 25, bold: true, color: "1F2D5C" }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 1 } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  sections: [{ properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], font: FONT, size: 18 })] })] }) },
    children: c }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(ROOT + "/docs/Project_Implementation_Report.docx", b); console.log("ok", tn, fn); });
