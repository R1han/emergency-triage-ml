// Builds docs/Emergency_Triage_IEEE_Paper.docx in the IEEE two-column conference layout.
// Run:  npm install (once, in docs/build), then  node paper.js
const fs = require("fs");
const path = require("path");
const { Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, AlignmentType, BorderStyle,
        SectionType, ShadingType } = require("docx");

const ROOT = path.join(__dirname, "..", "..");
const FIG = path.join(ROOT, "docs", "figures");
const FONT = "Times New Roman";
const COL = 5040;                 // one column, 3.5 in, in DXA
const WIDE = 10440;               // both columns, 7.25 in

// ---------------------------------------------------------------- building blocks
const run = (text, o = {}) => new TextRun({ text, font: FONT, size: 20, ...o });
const body = (text, o = {}) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 0, line: 228 }, indent: { firstLine: 200 },
  children: Array.isArray(text) ? text : [run(text)], ...o });
const roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"];
let h1n = 0, h2n = 0, fign = 0, tabn = 0;
const h1 = (text) => { h2n = 0; return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true,
  children: [run(`${roman[h1n++]}. ${text.toUpperCase()}`, { size: 20, smallCaps: false })] }); };
const h1plain = (text) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true, children: [run(text.toUpperCase())] });
const h2 = (text) => new Paragraph({ spacing: { before: 120, after: 60 }, keepNext: true,
  children: [run(`${String.fromCharCode(65 + h2n++)}. ${text}`, { italics: true })] });
const bullets = (items) => items.map((t) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, numbering: { reference: "dots", level: 0 },
  spacing: { after: 0, line: 228 }, children: [run(t)] }));

function pngSize(file) { const b = fs.readFileSync(file); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
function figure(name, widthIn, caption) {
  const file = path.join(FIG, name + ".png"), [w, h] = pngSize(file), px = Math.round(widthIn * 96);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: px, height: Math.round(px * h / w) },
                                altText: { title: caption, description: caption, name } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 140 }, children: [run(`Fig. ${++fign}.  ${caption}`, { size: 16 })] }),
  ];
}
function table(caption, headers, rows, widths) {
  const total = widths.reduce((a, b) => a + b, 0);
  const line = { style: BorderStyle.SINGLE, size: 6, color: "000000" }, none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const cell = (text, i, head, last) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA }, margins: { top: 30, bottom: 30, left: 50, right: 50 },
    shading: { type: ShadingType.CLEAR, fill: "FFFFFF" },
    borders: { top: head ? line : none, bottom: head || last ? line : none, left: none, right: none },
    children: [new Paragraph({ alignment: i ? AlignmentType.CENTER : AlignmentType.LEFT, keepNext: !last, keepLines: true,
                               children: [run(String(text), { size: 16, bold: head })] })] });
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 140, after: 0 }, keepNext: true, children: [run(`TABLE ${roman[tabn++]}`, { size: 16 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true, children: [run(caption.toUpperCase(), { size: 16 })] }),
    new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
      rows: [new TableRow({ cantSplit: true, children: headers.map((h, i) => cell(h, i, true, false)) }),
             ...rows.map((r, k) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, i, false, k === rows.length - 1)) }))] }),
    new Paragraph({ spacing: { after: 100 }, children: [] }),
  ];
}
const ref = (n, text) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 0, line: 200 }, indent: { left: 360, hanging: 360 },
  children: [run(`[${n}]\t${text}`, { size: 16 })] });

// ---------------------------------------------------------------- content
const title = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [run("What Arrival Data Can and Cannot Tell an Emergency Triage Model: A Multi-Year, Hospital-Held-Out Study with a Second-Look Alert", { size: 44 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[Author name]", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[Department]", { size: 20, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[Institute]", { size: 20, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[City, Country]", { size: 20 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [run("[email address]", { size: 20 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[Guide name]", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("[Department]", { size: 20, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, children: [run("[Institute]", { size: 20, italics: true })] }),
];

const abstract = [
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 100, line: 200 }, children: [
    run("Abstract", { bold: true, italics: true, size: 18 }),
    run("—Machine learning models for emergency department triage are usually trained to reproduce the level a nurse assigned and are validated on random splits of one year or one site. We ask two questions on eight years of the United States National Hospital Ambulatory Medical Care Survey (144,101 visits, 2015–2022): how well can information available at arrival reproduce the nurse’s five-level triage decision, and can the same information predict what happens to the patient? Models are developed on 2015–2021 with whole hospitals held out during tuning and tested once on 2022; intervals resample hospitals. Gradient-boosted trees reproduce the nurse only moderately (quadratic-weighted kappa 0.460) and find 12% of Level 1 patients. A model that copies the nurse ranks critical outcomes worse than the nurse’s own level (AUC 0.699 against 0.763). A model trained directly on outcomes does better (0.846), and better still when given the nurse’s level (0.865). Used as a second-look alert on patients the nurse placed at Level 3–5, it catches 52% of the critical patients in that group at 12 alerts per 100 patients. Results hold year by year and with a whole census region held out. We report the negative results alongside the positive ones, and release the pipeline, tests and a browser application.", { bold: true, size: 18 }) ] }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160, line: 200 }, children: [
    run("Keywords", { bold: true, italics: true, size: 18 }),
    run("—emergency department triage, clinical decision support, gradient boosting, external validation, calibration, cost-sensitive decision, decision curve analysis", { bold: true, size: 18 }) ] }),
];

const intro = [
  h1("Introduction"),
  body("Triage is the first clinical decision in an emergency department (ED). A nurse assigns each arriving patient an acuity level, commonly on the five-level Emergency Severity Index (ESI) [5], and that level decides how long the patient waits. Under-triage delays care for a patient who is sicker than they look. Over-triage spends scarce attention on patients who could have waited. Both happen often, and the decision varies between nurses and between hospitals."),
  body("Machine learning has been proposed as decision support for this step [1]–[4]. Two habits in that literature make the reported accuracy hard to interpret. First, many models are trained to reproduce the triage level the nurse recorded. A model trained this way can at best agree with the nurse; it cannot show that it is better than the nurse, because the nurse’s label is the definition of correct. Second, models are often validated on random splits of the visits. Visits from one hospital share staff and habits, so a random split lets the model see the test hospitals during training and tells us little about a new hospital or a later year."),
  body("This paper separates the two things a triage model could be asked to do, and validates each without those shortcuts. Task 1 reproduces the nurse’s triage level. Task 2 predicts what happened to the patient: a critical outcome, or admission to hospital. Both use only information available at arrival. Our contributions are:"),
  ...bullets([
    "A multi-year study on public data (2015–2022) with a later year held out as the test set, whole hospitals held out during tuning, and confidence intervals that resample hospitals.",
    "Evidence that a model copying the nurse ranks patient outcomes worse than the nurse, while a model trained on outcomes ranks them better and adds to the nurse’s level.",
    "A second-look alert that turns the outcome model into a concrete use: flagging high-risk patients among those the nurse placed at low acuity, with its workload and yield measured on a later year.",
    "Checks that are often omitted: calibration under a shift in outcome rates, year-by-year and region-held-out validation, survey-design national estimates, results by patient group, and a record of the ideas that were tested and did not help.",
  ]),
];

const related = [
  h1("Related Work"),
  body("Levin et al. [1] trained a random forest on triage data from several EDs to predict critical care, emergency procedures and admission, and showed that it separated patients by outcome better than ESI, particularly within the large Level 3 group. Raita et al. [2] used the same national survey as this study (2007–2015, adults) and found that four machine learning models predicted critical care and hospitalization better than a reference model built on ESI. Hong et al. [3] predicted admission from triage information and history at three EDs with gradient boosting and deep networks. Kwon et al. [4] validated a deep-learning triage score on a national Korean registry."),
  body("These studies establish that arrival data carries outcome information. They leave three gaps that this study addresses. They validate on random or single-period splits, so performance on a later year or an unseen hospital is not shown. They report discrimination but rarely whether the predicted risks are the right size, which matters once a threshold is set [14]. And they stop at a score, without measuring a specific way of using it next to the nurse. Decision curve analysis [8] and internal–external validation [9] are the standard tools for the last two points, and the TRIPOD statement [10] asks for all of them to be reported."),
];

const methodsA = [
  h1("Data and Methods"),
  h2("Data"),
  body("The National Hospital Ambulatory Medical Care Survey (NHAMCS) is an annual probability sample of visits to United States hospital EDs, abstracted from the medical record [11]. We pooled the eight public-use ED files for 2015–2022: 144,101 visits. The triage level was recorded for 99,241 of them (69%); the rest come from hospitals that do not triage, or have the field unknown or blank. Fig. 1 shows the design. Visits from 2015–2021 form the development set and 2022 is the test set, used once. Hospital identifiers are not linkable across years, so a hospital is identified by its year and code."),
  body("Task 1 needs a triage level and uses the 99,241 visits that have one. Task 2 does not, so it uses all visits, including the 31% that Task 1 must discard. Outcomes are defined from the record: a critical outcome is admission to a critical care unit, operating room or cardiac catheterization laboratory, or death in the ED or hospital; admission is admission to the hospital or its observation unit, or transfer to another hospital. Critical outcomes occurred in 2.1–2.8% of visits in 2015–2019 and in 3.2–4.1% from 2020."),
];

const methodsB = [
  h2("Inputs"),
  body("Only information known when the patient arrives is used: age, sex, arrival by ambulance and transfer status, arrival hour and weekday, residence, six vital signs, pain score, the first two coded reasons for visit, whether the patient was seen in the last 72 hours, visit type, and 22 chronic conditions from the history. Derived inputs are the shock index, counts of vital signs not taken, and flags for the ESI danger-zone vital signs, whose limits depend on age [5]. The survey’s missing-value codes are decoded by their meaning: blank becomes missing, unknown and not applicable are kept as categories, and a pulse found only by Doppler becomes a flag."),
  body("The survey holds no free text. As the nearest substitute, the names of the first three reasons for visit are tokenized, and each word that occurs in at least 0.2% of training visits becomes a binary input. This lets a rare complaint share information with common ones that use the same words. Payment source, race and ethnicity are never inputs; they are used only to audit the results. Diagnoses, tests, medications and outcomes are excluded because they are recorded after triage."),
  h2("Models and Decision Rule"),
  body("For Task 1 we compare multinomial logistic regression, a random forest (bagging), gradient-boosted trees (boosting; XGBoost [6]) and a two-layer perceptron against a baseline that always predicts Level 3. A stacked ensemble [17], a logistic regression fitted on the out-of-fold probabilities of the four models, is reported alongside them. Numeric inputs are median-imputed with a missing-value indicator; categorical inputs are one-hot encoded with codes seen fewer than 50 times pooled. All preprocessing sits inside the pipeline and is fitted on training folds only [15]."),
  body("No class weights are used. Reweighting classes distorts the predicted probabilities, and a decision made on distorted probabilities cannot be called cost-optimal. The models are instead trained to give honest probabilities, and the cost of under-triage is applied when a level is chosen [12]: the predicted level minimizes the expected cost, where an error costs its distance in levels and under-triage costs w times more than over-triage. The weight w is the one with the lowest under-triage that keeps over-triage within 35% on development data, the upper bound accepted for trauma triage [13]; this gives w = 2."),
  body("For Task 2, gradient-boosted trees predict each outcome from the same inputs. A second version also receives the nurse’s level, for use after triage."),
  h2("Validation"),
  body("Hyperparameters are chosen by grid search with five-fold cross-validation on the development set, with whole hospitals held out, and models are selected by log loss, a proper scoring rule. The test year is used once, after selection. All confidence intervals are 95% percentile intervals from 1,000 bootstrap replicates that resample whole hospitals, because visits within a hospital are correlated."),
  body("Because outcome rates drifted, the Task 2 risks are recalibrated by a logistic model fitted on the two most recent development years, using risks predicted with the visit’s hospital held out. This changes the size of the risks and not their order. We additionally train on every year before each of 2018–2022 and test on that year; hold out each of the four census regions from training and test on it in 2022, as internal–external validation [9]; and compute national estimates with the survey weights and intervals that resample sampling units within strata."),
  body("Task 1 is reported by quadratic-weighted kappa, under-triage and over-triage against the nurse, and recall of Level 1. Task 2 is reported by the area under the ROC curve (AUC), calibration [14] and decision curve analysis [8]. Feature attribution uses SHAP values [7]."),
  h2("Second-Look Alert"),
  body("The alert is applied after the nurse has triaged. Among patients placed at Level 3–5, it flags those whose risk of a critical outcome, from the model that includes the nurse’s level, exceeds a cut-off. Cut-offs are the 95th, 90th and 80th percentiles of that risk on development data and are applied unchanged to 2022."),
];

const resultsA = [
  h1("Results"),
  h2("Reproducing the Nurse’s Level"),
  body("Table I compares the models on 2022. Among the single models, gradient boosting had the lowest cross-validated log loss and was selected for the analyses that follow. The four are close: quadratic-weighted kappa lies between 0.424 and 0.462, against 0 for the baseline. The stacked ensemble is slightly better again (kappa 0.478, 95% CI 0.450\u20130.506), a gain too small to change any conclusion below. The selected model agrees with the nurse moderately (kappa 0.460, 95% CI 0.433–0.487) and assigns Level 1 to only 12% of the nurse’s Level 1 patients. Its probabilities are well calibrated on the later year (expected calibration error 0.014) and rank urgent patients well: the AUC for separating Level 1 from the rest is 0.816, and 0.821 for Level 1–2. The information is present; the boundaries between adjacent levels are what arrival data cannot reproduce."),
  ...table("Task 1 on the 2022 test set (10,207 visits). CV = cross-validated log loss with hospitals held out",
    ["Model", "CV", "Kappa", "Under", "Over", "L1"],
    [["Always Level 3", "–", "0.000", "17.0%", "30.7%", "0%"], ["Logistic regression", "0.982", "0.462", "22.9%", "16.1%", "10%"],
     ["Random forest", "0.985", "0.424", "23.9%", "15.6%", "6%"], ["Neural network", "0.983", "0.460", "22.9%", "16.3%", "9%"],
     ["Gradient boosting", "0.971", "0.460", "22.9%", "16.0%", "12%"], ["  with cost rule (w = 2)", "0.971", "0.414", "13.2%", "27.9%", "13%"], ["Stacked ensemble", "0.966", "0.478", "23.0%", "15.4%", "12%"]],
    [1700, 560, 660, 700, 700, 620]),
  body("The cost-sensitive rule lowers under-triage from 22.9% to 13.2% and raises the share of Level 1–2 patients kept at Level 1–2 from 27% to 44%. It does so by raising over-triage from 16.0% to 27.9%, and kappa falls to 0.414. This is a trade and not a free gain."),
  body("Validation choice changes the picture. With random folds, which share hospitals between training and validation, cross-validated kappa is 0.461; with hospitals held out it is 0.455. Removing the reason-for-visit inputs lowers kappa from 0.455 to 0.261, while removing every vital sign and the pain score lowers it only to 0.436. The age-adjusted danger-zone flags and the medical history change it by 0.004 or less."),
];

const resultsB = [
  h2("Predicting Outcomes"),
  body("Fig. 2 and Table II give the central result. On the 10,207 test visits with a triage level, 415 had a critical outcome. The nurse’s level ranks them with AUC 0.763. The Task 1 model’s level, which is what a model that copies the nurse would deliver, ranks them worse, at 0.699. The outcome model reaches 0.846, a gain of 0.084 over the nurse (95% CI 0.057–0.110), and 0.865 when it also receives the nurse’s level. The pattern is the same for admission. The gain from adding the nurse’s level shows that the nurse observes something the recorded arrival data does not hold."),
  ...table("Ranking patients by outcome on 2022: AUC (95% CI)",
    ["Score", "Critical outcome", "Admission"],
    [["Nurse’s triage level", "0.763 (0.738–0.791)", "0.730 (0.715–0.745)"], ["Task 1 model’s level", "0.699 (0.678–0.721)", "0.681 (0.669–0.693)"],
     ["Outcome model, no history", "0.830 (0.806–0.854)", "0.833 (0.821–0.846)"], ["Outcome model", "0.846 (0.826–0.869)", "0.845 (0.833–0.858)"],
     ["Outcome model + nurse", "0.865 (0.844–0.886)", "0.857 (0.845–0.868)"]],
    [1900, 1570, 1570]),
  body("On all 16,025 visits of 2022, including those without a triage level, the outcome model reaches 0.855 for critical outcome and 0.839 for admission. The medical history contributes 0.016 and 0.012 of AUC. Within the nurse’s Level 3, the third of patients with the highest predicted admission risk were admitted 31.3% of the time and had a critical outcome 7.2% of the time, against 3.5% and 0.6% for the lowest third."),
  body("Before recalibration the critical-outcome risk ran low in 2022: the observed rate was 1.23 times the mean predicted risk. Recalibration on the two latest development years brings the ratio to 1.06, and to 1.00 for admission, with a calibration slope of 0.98 for both. On the decision curve, acting on the outcome model gives a higher net benefit than acting on the nurse’s Level 1–2 at every threshold examined: 17.9 against 14.8 per 1,000 patients at a 5% risk threshold, and 10.8 against 6.2 at 10%."),
];

const resultsC = [
  h2("Second-Look Alert"),
  body("Of the 415 patients with a critical outcome, the nurse placed 185 (45%) at Level 3–5. They are 2.2% of the 8,473 patients at those levels. Table III and Fig. 3 show what the alert recovers. At the standard setting it flags 12.1 patients in every 100 and catches 52% of those 185; about one alert in eleven is a patient who goes on to a critical outcome."),
  ...table("Second-look alert on 2022, patients the nurse placed at Level 3–5",
    ["Alerts per 100", "Critical caught (95% CI)", "Alerts critical"],
    [["6.0", "34% (24–43%)", "12%"], ["12.1", "52% (44–61%)", "10%"], ["24.0", "75% (66–82%)", "7%"]],
    [1300, 2200, 1540]),
  body("With one cut-off for all ages the alert fires for 2 in 100 children, 8 in 100 adults under 65 and 36 in 100 patients aged 65 and over, and catches 29%, 41% and 70% of their critical cases, at a similar precision of 9–10%. Giving every age group the same alert rate was tested and catches fewer critical patients for the same number of alerts (42% against 52%; difference 10 points, 95% CI 3–18). If fewer alerts are wanted, raising the single cut-off is the better lever."),
  h2("Robustness"),
  body("Table IV gives the temporal validation. Training on all earlier years and testing on each year from 2018 to 2022, the critical-outcome AUC stays between 0.851 and 0.870 and kappa between 0.427 and 0.471. With each census region held out of training, the critical-outcome AUC on that region in 2022 is 0.796, 0.852, 0.883 and 0.835, within 0.02 of a model that saw all regions; calibration varies more, with the observed rate 1.78 times the predicted risk in the Midwest. Weighted to the national population with design-based intervals, the critical-outcome AUC is 0.862 (0.844–0.880), the admission AUC 0.843 (0.827–0.859) and kappa 0.486 (0.456–0.514). Training on 2021 alone gives a kappa of 0.385; on all seven years, 0.414."),
  ...table("Trained on all earlier years, tested on each year",
    ["Test year", "Kappa", "Critical AUC", "Admission AUC"],
    [["2018", "0.427", "0.852", "0.841"], ["2019", "0.465", "0.855", "0.850"], ["2020", "0.471", "0.870", "0.847"], ["2021", "0.445", "0.851", "0.850"], ["2022", "0.460", "0.855", "0.839"]],
    [1100, 1100, 1420, 1420]),
  body("By patient group, under-triage against the nurse lies between 12% and 16% for every age, sex, race or ethnicity and payer group. The critical-outcome AUC is 0.855 for patients under 18, 0.843 for ages 18–64 and 0.768 for 65 and over. The main drivers of the critical-outcome risk are the words of the reasons for visit (20% of total attribution), arrival by ambulance (12%), age (12%) and the number of chronic conditions (7%)."),
  h2("Ideas Tested and Not Adopted"),
  body("Each of the following was tested on development data with hospitals held out and did not help: a children-only model (critical-outcome AUC 0.829 against 0.865 for the all-ages model in children); a model for patients 65 and over (0.793 against 0.803); a wider hyperparameter search with slower learning; weighting recent years more; training on the latest three years only; and class-conditional conformal prediction sets, which reach their 90% coverage but hold 3.5 of the 5 levels on average. For the class imbalance in Task 1, synthetic minority oversampling (SMOTE [16]) applied to the training folds raised Level 1 recall from 10.6% to 11.6% while calibration error rose from 0.009 to 0.025; class weights raised it to 26.3% at a calibration error of 0.062 and with more under-triage and more over-triage. Both were set aside in favour of unweighted training with the cost-sensitive rule. Two changes were adopted on the same evidence: the reason-name words (critical-outcome AUC 0.861 to 0.867, kappa 0.442 to 0.455) and the two-year recalibration."),
];

const discussion = [
  h1("Discussion"),
  body("The two tasks give opposite answers, and the difference explains a confusion in the literature. A model can only be shown to beat the nurse against something other than the nurse’s label. Against outcomes, the model trained on that label is worse than the label itself, because it reproduces the nurse’s decision with less information than the nurse had. The model trained on outcomes is better because it is solving a different problem with the same inputs. Reports of triage models that match the nurse should therefore say which of the two they measured."),
  body("The outcome model is most useful where the nurse and the model disagree, and the alert is built on that. It does not replace the triage level. It asks for a second look at about one low-acuity patient in eight, and half of the low-acuity patients who go on to a critical outcome are among them. Whether that workload is acceptable is a local decision; the trade-off curve lets a department choose."),
  body("Limitations. The data is a United States survey abstracted from records, not a live triage system, and triage practice differs between countries; local validation is required before any use. Almost a third of visits have no recorded triage level, and many hospitals never assign Level 1, which limits Task 1. The chronic conditions are abstracted from the whole chart, so a condition first found during the visit could appear; results are given with and without them. There are no triage notes and no repeated vital signs, which is the likely reason ranking is weakest in patients 65 and over, whose common complaints need tests to tell apart. Outcome rates shifted from 2020, and the risks need recalibration and monitoring wherever they are used."),
];

const conclusion = [
  h1("Conclusion"),
  body("On eight years of national data, validated on a later year with hospitals held out, information available at arrival reproduces nurse triage only moderately but predicts critical outcomes and admission better than the nurse’s level, and best in combination with it. A second-look alert built on this catches half of the critical patients who were triaged to low acuity, at 12 alerts per 100 such patients. Future work is a prospective evaluation in one department, the addition of triage notes and repeated vital signs, and monitoring of calibration over time."),
];

const refs = [
  h1plain("References"),
  ref(1, "S. Levin et al., “Machine-learning-based electronic triage more accurately differentiates patients with respect to clinical outcomes compared with the Emergency Severity Index,” Ann. Emerg. Med., vol. 71, no. 5, pp. 565–574, 2018."),
  ref(2, "Y. Raita et al., “Emergency department triage prediction of clinical outcomes using machine learning models,” Crit. Care, vol. 23, art. 64, 2019."),
  ref(3, "W. S. Hong, A. D. Haimovich, and R. A. Taylor, “Predicting hospital admission at emergency department triage using machine learning,” PLoS ONE, vol. 13, no. 7, e0201016, 2018."),
  ref(4, "J. Kwon et al., “Validation of deep-learning-based triage and acuity score using a large national dataset,” PLoS ONE, vol. 13, no. 10, e0205836, 2018."),
  ref(5, "N. Gilboy, P. Tanabe, D. Travers, and A. M. Rosenau, Emergency Severity Index (ESI): A Triage Tool for Emergency Department Care, Version 4, Implementation Handbook. Rockville, MD, USA: AHRQ, 2012."),
  ref(6, "T. Chen and C. Guestrin, “XGBoost: A scalable tree boosting system,” in Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discovery Data Mining, 2016, pp. 785–794."),
  ref(7, "S. M. Lundberg and S.-I. Lee, “A unified approach to interpreting model predictions,” in Adv. Neural Inf. Process. Syst., vol. 30, 2017."),
  ref(8, "A. J. Vickers and E. B. Elkin, “Decision curve analysis: A novel method for evaluating prediction models,” Med. Decis. Making, vol. 26, no. 6, pp. 565–574, 2006."),
  ref(9, "E. W. Steyerberg and F. E. Harrell, “Prediction models need appropriate internal, internal-external, and external validation,” J. Clin. Epidemiol., vol. 69, pp. 245–247, 2016."),
  ref(10, "G. S. Collins, J. B. Reitsma, D. G. Altman, and K. G. M. Moons, “Transparent reporting of a multivariable prediction model for individual prognosis or diagnosis (TRIPOD): The TRIPOD statement,” Ann. Intern. Med., vol. 162, no. 1, pp. 55–63, 2015."),
  ref(11, "National Center for Health Statistics, “National Hospital Ambulatory Medical Care Survey: Emergency department public-use data files, 2015–2022,” Hyattsville, MD, USA."),
  ref(12, "C. Elkan, “The foundations of cost-sensitive learning,” in Proc. 17th Int. Joint Conf. Artif. Intell., 2001, pp. 973–978."),
  ref(13, "American College of Surgeons Committee on Trauma, Resources for Optimal Care of the Injured Patient. Chicago, IL, USA: American College of Surgeons, 2014."),
  ref(14, "B. Van Calster et al., “Calibration: The Achilles heel of predictive analytics,” BMC Med., vol. 17, art. 230, 2019."),
  ref(15, "F. Pedregosa et al., “Scikit-learn: Machine learning in Python,” J. Mach. Learn. Res., vol. 12, pp. 2825–2830, 2011."),
  ref(16, "N. V. Chawla, K. W. Bowyer, L. O. Hall, and W. P. Kegelmeyer, \u201cSMOTE: Synthetic minority over-sampling technique,\u201d J. Artif. Intell. Res., vol. 16, pp. 321\u2013357, 2002."),
  ref(17, "D. H. Wolpert, \u201cStacked generalization,\u201d Neural Netw., vol. 5, no. 2, pp. 241\u2013259, 1992."),
];

// ---------------------------------------------------------------- assemble
const page = { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1440, left: 900, right: 900 } };
const one = (children, first) => ({ properties: { page, type: first ? undefined : SectionType.CONTINUOUS }, children });
const two = (children) => ({ properties: { page, type: SectionType.CONTINUOUS, column: { count: 2, space: 360, equalWidth: true } }, children });

const doc = new Document({
  creator: "[Author name]", title: "What Arrival Data Can and Cannot Tell an Emergency Triage Model",
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  numbering: { config: [{ reference: "dots", levels: [{ level: 0, format: "bullet", text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 360, hanging: 200 } } } }] }] },
  sections: [
    one(title, true),
    two([...abstract, ...intro, ...related, ...methodsA]),
    one(figure("fig_study_design", 5.6, "Study design. Models are developed on 2015–2021 and tested once on 2022. Task 1 uses visits with a recorded triage level; Task 2 uses all visits.")),
    two([...methodsB, ...resultsA]),
    one(figure("fig_outcome_ranking", 6.6, "Ranking of patients by outcome on the 2022 test set (AUC with 95% intervals that resample hospitals). The model that copies the nurse ranks outcomes worse than the nurse’s own level; the model trained on outcomes ranks them better.")),
    two(resultsB),
    one(figure("fig_alert", 6.2, "Second-look alert on patients the nurse placed at Level 3–5 in 2022. Left: share of the critical patients in that group caught, against alerts per 100 patients. Right: the standard alert by age group, with one cut-off for all ages.")),
    two([...resultsC, ...discussion, ...conclusion, ...refs]),
  ],
});

const out = path.join(ROOT, "docs", "Emergency_Triage_IEEE_Paper.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("wrote", out, buf.length, "bytes"); });
