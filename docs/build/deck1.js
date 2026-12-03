// Builds docs/Triage_Study_Problem_Objectives_Literature.pptx.  Run:  node deck1.js
const L = require("./deck_lib.js");
const { make, fit, stat, bullets, caption, iconCircle, tbl, finish, titleSlide } = L;
const OUT = require("path").join(__dirname, "..", "Triage_Study_Problem_Objectives_Literature.pptx");

(async () => {
  const { pres, C } = make("Emergency triage priority prediction  |  Problem, objectives, literature");
  const content = (section, title, notes) => {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    s.addNotes(notes);
    return s;
  };

  // 1 Title
  titleSlide(pres, "Problem, objectives and literature review",
    "This deck introduces the problem the project tackles, what it sets out to do and the work it builds on. The second deck covers method, results and the app. Author, guide and institute details are placeholders to be filled in.");

  // 2 The triage problem
  pres.addSection({ title: "Problem" });
  let s = content("Problem", "The triage problem",
    "When a patient arrives at the emergency department a nurse assigns one of five urgency levels, using a standard scale such as the Emergency Severity Index. The level decides who is seen first. The percentages shown are the 2022 mix in the data used here, so most patients sit in the middle levels.");
  s.addText("A nurse sorts every arrival into one of five levels in a few minutes [5].", { x: 0.5, y: 1.15, w: 9, h: 0.4, fontSize: 16, color: "141A3C", margin: 0, isTextBox: true, objectName: "lead" });
  const lv = [["1", "Immediate", "1.4%", "5563F5"], ["2", "Emergent", "15.6%", "6F7BF7"], ["3", "Urgent", "52.3%", "8993F9"], ["4", "Semi-urgent", "27.7%", "A3ABFB"], ["5", "Non-urgent", "3.0%", "BDC3FC"]];
  lv.forEach((l, i) => {
    const x = 0.5 + i * 1.84;
    s.addShape("roundRect", { x, y: 1.8, w: 1.7, h: 2.5, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "level-card " + l[0] });
    iconCircle(s, C, x + 0.55, 1.95, 0.6, l[0], l[3], i < 3 ? "FFFFFF" : "141A3C");
    s.addText("Level " + l[0], { x: x + 0.1, y: 2.65, w: 1.5, h: 0.3, fontSize: 14, bold: true, color: "141A3C", align: "center", margin: 0, isTextBox: true, objectName: "level-name" });
    s.addText(l[1], { x: x + 0.1, y: 2.95, w: 1.5, h: 0.3, fontSize: 14, color: "141A3C", align: "center", margin: 0, isTextBox: true, objectName: "level-label" });
    s.addText(l[2], { x: x + 0.1, y: 3.45, w: 1.5, h: 0.55, fontFace: "Cambria", bold: true, fontSize: 28, color: "5563F5", align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "level-share" });
  });
  caption(s, "Share of 2022 visits with a recorded level (10,207 visits). Source: NHAMCS emergency department files [11].", 0.5, 4.55, 9, 0.3, { size: 12 });

  // 3 Why it matters
  s = content("Problem", "Why triage errors matter",
    "Two errors cost differently. Under-triage means a sicker patient is put at a lower level than they need and may wait too long. Over-triage uses scarce resources on patients who did not need them. In 2022, 185 of the 415 patients who went on to a critical outcome had been placed at Level 3 to 5 by the nurse, which is the gap this project looks at.");
  stat(s, C, 0.5, 1.3, 4.2, 1.6, "185 of 415", "critical patients in 2022 were given Level 3-5 by the nurse", { numSize: 36 });
  s.addShape("roundRect", { x: 5.0, y: 1.3, w: 4.5, h: 1.6, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "under card" });
  s.addText("Under-triage", { x: 5.2, y: 1.4, w: 4.1, h: 0.35, fontSize: 18, bold: true, color: "5563F5", margin: 0, isTextBox: true, objectName: "h" });
  s.addText("A sicker patient gets a less urgent level and waits longer than they should.", { x: 5.2, y: 1.8, w: 4.1, h: 0.9, fontSize: 14, color: "141A3C", margin: 0, valign: "top", isTextBox: true, objectName: "t" });
  s.addShape("roundRect", { x: 0.5, y: 3.15, w: 4.2, h: 1.6, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "over card" });
  s.addText("Over-triage", { x: 0.7, y: 3.25, w: 3.8, h: 0.35, fontSize: 18, bold: true, color: "5563F5", margin: 0, isTextBox: true, objectName: "h" });
  s.addText("A well patient gets a more urgent level and uses resources others need.", { x: 0.7, y: 3.65, w: 3.8, h: 0.9, fontSize: 14, color: "141A3C", margin: 0, valign: "top", isTextBox: true, objectName: "t" });
  s.addShape("roundRect", { x: 5.0, y: 3.15, w: 4.5, h: 1.6, rectRadius: 0.08, fill: { color: "2F3A8F" }, line: { color: "2F3A8F", width: 0.75 }, objectName: "balance card" });
  s.addText("The two errors trade against each other, so any model must say which one it is willing to accept.", { x: 5.2, y: 3.25, w: 4.1, h: 1.4, fontSize: 16, color: "FFFFFF", margin: 0, valign: "middle", isTextBox: true, objectName: "t" });

  // 4 Research gap
  s = content("Problem", "The research gap",
    "Many published models learn to copy the nurse's label, so at best they match the nurse. Many also check themselves with a random split of one site or one year, which lets the same hospital or period sit on both sides and flatters the result. This study asks a different question: does arrival data rank real outcomes better than the nurse does, and does that survive a harder test.");
  const colw = 4.35;
  s.addShape("roundRect", { x: 0.5, y: 1.3, w: colw, h: 3.6, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "typical card" });
  s.addText("Common in prior work", { x: 0.75, y: 1.4, w: 3.9, h: 0.4, fontSize: 18, bold: true, color: "6B7280", margin: 0, isTextBox: true, objectName: "h" });
  bullets(s, ["Predict the nurse's own label, so the ceiling is the nurse", "Validate with random splits on one site or one year", "Report accuracy, with little on calibration or subgroups"], 0.75, 1.95, 3.85, 2.8, { size: 15, gap: 10 });
  s.addShape("roundRect", { x: 5.15, y: 1.3, w: colw, h: 3.6, rectRadius: 0.08, fill: { color: "2F3A8F" }, line: { color: "2F3A8F", width: 0.75 }, objectName: "ours card" });
  s.addText("This study", { x: 5.4, y: 1.4, w: 3.9, h: 0.4, fontSize: 18, bold: true, color: "FFFFFF", margin: 0, isTextBox: true, objectName: "h" });
  bullets(s, ["Also scores real outcomes: critical care, operating room, cath lab, death", "Tests on a later year, with whole hospitals held out", "Checks calibration, subgroups, regions and year by year"], 5.4, 1.95, 3.85, 2.8, { size: 15, gap: 10, color: "FFFFFF" });

  // 5 Objectives
  pres.addSection({ title: "Objectives" });
  s = content("Objectives", "Objectives",
    "There are two prediction tasks and one cross-cutting aim. The first task asks how closely arrival data can reproduce the nurse's level. The second asks whether a model trained on outcomes can rank patients by risk better than the nurse's level. Both are judged under honest validation: a later test year, hospitals held out and intervals that resample hospitals.");
  const obj = [["1", "Reproduce the nurse's level", "Predict the 5-level triage level from arrival data and compare four models with an always-Level-3 baseline."],
    ["2", "Predict real outcomes", "Predict a critical outcome and hospital admission, and compare the ranking with the nurse's own level."],
    ["3", "Validate honestly", "Test on a later year used once, hold out whole hospitals, check calibration, subgroups and regions."]];
  obj.forEach((o, i) => {
    const y = 1.3 + i * 1.2;
    s.addShape("roundRect", { x: 0.5, y, w: 9, h: 1.05, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "objective card " + o[0] });
    iconCircle(s, C, 0.7, y + 0.2, 0.65, o[0]);
    s.addText(o[1], { x: 1.6, y: y + 0.1, w: 7.7, h: 0.35, fontSize: 18, bold: true, color: "141A3C", margin: 0, isTextBox: true, objectName: "h" });
    s.addText(o[2], { x: 1.6, y: y + 0.47, w: 7.7, h: 0.5, fontSize: 14, color: "141A3C", margin: 0, valign: "top", isTextBox: true, objectName: "t" });
  });

  // 6 Dataset
  pres.addSection({ title: "Data and scope" });
  s = content("Data and scope", "The dataset at a glance",
    "The data are the public-use emergency department files of the National Hospital Ambulatory Medical Care Survey for 2015 to 2022. There are 144,101 visits and 99,241 of them have a recorded triage level. Visits from 2015 to 2021 are used for development, and 2022 is held back as the test set and used once.");
  stat(s, C, 0.5, 1.3, 2.15, 1.5, "144,101", "visits, 2015-2022", { numSize: 28 });
  stat(s, C, 2.8, 1.3, 2.15, 1.5, "99,241", "with a recorded triage level", { numSize: 28 });
  stat(s, C, 5.1, 1.3, 2.15, 1.5, "128,076", "development visits, 2015-2021", { numSize: 28 });
  stat(s, C, 7.4, 1.3, 2.1, 1.5, "16,025", "test visits, 2022, used once", { numSize: 28 });
  s.addText("Source: CDC NHAMCS emergency department public-use files [11]", { x: 0.5, y: 3.05, w: 9, h: 0.3, fontSize: 14, bold: true, color: "141A3C", margin: 0, isTextBox: true, objectName: "src" });
  bullets(s, ["Triage level: 1 Immediate, 2 Emergent, 3 Urgent, 4 Semi-urgent, 5 Non-urgent", "Triage task uses visits with a level: 89,034 for development, 10,207 for the 2022 test from 147 hospitals", "Outcome task uses all visits, including those with no level recorded"], 0.5, 3.45, 9, 1.5, { size: 16, gap: 10 });

  // 7 Scope and inputs
  s = content("Data and scope", "Scope and inputs",
    "Only what is known when the patient arrives is used, so the model could in principle run at the triage desk. Payment type and race or ethnicity are never inputs, because they must not influence triage. Diagnoses and outcomes are never inputs either, because they are only known later.");
  s.addShape("roundRect", { x: 0.5, y: 1.3, w: 5.2, h: 3.6, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "used card" });
  iconCircle(s, C, 0.7, 1.45, 0.5, "+");
  s.addText("Known at arrival, used", { x: 1.35, y: 1.45, w: 4.2, h: 0.5, fontSize: 18, bold: true, color: "141A3C", valign: "middle", margin: 0, isTextBox: true, objectName: "h" });
  bullets(s, ["Age, sex, arrival mode, arrival time", "Six vital signs, pain score, shock index", "Age-adjusted danger-zone flags [5]", "Reason-for-visit codes and the words of their names", "22 medical-history conditions", "Recent-visit history"], 0.7, 2.1, 4.8, 2.7, { size: 14, gap: 5 });
  s.addShape("roundRect", { x: 5.9, y: 1.3, w: 3.6, h: 3.6, rectRadius: 0.08, fill: { color: "2F3A8F" }, line: { color: "2F3A8F", width: 0.75 }, objectName: "never card" });
  iconCircle(s, C, 6.1, 1.45, 0.5, "x", "98A2B8");
  s.addText("Never inputs", { x: 6.75, y: 1.45, w: 2.6, h: 0.5, fontSize: 18, bold: true, color: "FFFFFF", valign: "middle", margin: 0, isTextBox: true, objectName: "h" });
  bullets(s, ["Payment type", "Race and ethnicity", "Diagnoses", "Tests and medicines", "Outcomes"], 6.1, 2.1, 3.2, 2.0, { size: 14, gap: 5, color: "FFFFFF" });
  s.addText("Fairness is audited afterwards, not built in.", { x: 6.1, y: 4.1, w: 3.2, h: 0.65, fontSize: 13, italic: true, color: "DDE0FD", margin: 0, valign: "top", isTextBox: true, objectName: "note" });

  // 8 Literature 1
  pres.addSection({ title: "Literature" });
  s = content("Literature", "Literature: machine-learning triage",
    "Four studies are closest to this one. Levin and colleagues and Raita and colleagues showed that machine-learning models can separate clinical outcomes better than the standard triage scale. Hong and colleagues focused on predicting admission at triage. Kwon and colleagues built a deep-learning score on a national dataset. None of them is reproduced here; they frame the questions.");
  tbl(s, ["Study", "Setting and data", "What it predicts", "Relevance here"], [
    ["Levin et al. 2018 [1]", "Electronic health records from emergency departments", "Clinical outcomes, compared with the ESI", "Outcome-based triage can beat the ESI at separating patients"],
    ["Raita et al. 2019 [2]", "Emergency department visit data", "Critical care and hospitalisation at triage", "Same two outcome families as this study"],
    ["Hong et al. 2018 [3]", "Hospital triage records", "Hospital admission at triage", "Admission is the second outcome here"],
    ["Kwon et al. 2018 [4]", "Large national emergency dataset", "Triage and acuity score by deep learning", "National-scale validation of a learned acuity score"],
  ], 0.5, 1.3, 9, [1.7, 2.4, 2.4, 2.5], { size: 12, rowH: 0.7, leftAll: true, name: "prior work table" });
  caption(s, "Descriptions are summaries of each paper's aim; see the reference list for full citations.", 0.5, 4.85, 9, 0.3, { size: 12 });

  // 9 Literature 2
  s = content("Literature", "Literature: methods and standards",
    "The remaining references supply the tools and the standards. The Emergency Severity Index defines the five levels. XGBoost is the main model and SHAP explains it. Decision curves and internal-external validation set how the model is judged, and TRIPOD guides the reporting. Cost-sensitive learning motivates the rule that makes under-triage cost more than over-triage.");
  tbl(s, ["Reference", "Role in this study"], [
    ["Gilboy et al., ESI v4 [5]", "Defines the five levels and the danger-zone vital signs"],
    ["Chen and Guestrin, XGBoost [6]", "The selected model for both tasks"],
    ["Lundberg and Lee, SHAP [7]", "Attribution of predictions to inputs"],
    ["Vickers and Elkin, decision curves [8]", "Net benefit of acting on a risk score"],
    ["Steyerberg and Harrell [9]", "Internal and internal-external validation"],
    ["Collins et al., TRIPOD [10]", "Reporting of a prediction model"],
    ["NCHS, NHAMCS files [11]", "The data source"],
    ["Elkan, cost-sensitive learning [12]", "Decision rule weighing under-triage more"],
  ], 0.5, 1.3, 9, [3.6, 5.4], { size: 13, rowH: 0.4, leftAll: true, name: "methods table" });

  // 10 Approach
  pres.addSection({ title: "Approach" });
  s = content("Approach", "Proposed approach",
    "The 2015 to 2021 visits are used to build and tune the models and 2022 is kept aside as a single final test. The two tasks run on different subsets: the triage task needs a recorded level, the outcome task uses every visit. Tuning is by grid search and always holds out whole hospitals, and confidence intervals resample hospitals as well. The methods are grid search for tuning, a comparison of bagging, boosting and stacking, SHAP for explanation, and a comparison of class-imbalance handling (SMOTE, class weights and a cost-sensitive rule).");
  fit(s, "fig_study_design", 0.5, 1.2, 6.5, 3.2, "Study design diagram: development 2015-2021, test 2022, two tasks");
  bullets(s, ["Build on 2015-2021, test once on 2022", "Task 1 on visits with a level; task 2 on all visits", "Hospitals held out when tuning; intervals resample hospitals"], 7.2, 1.5, 2.3, 3.2, { size: 14, gap: 10 });
  s.addText([{ text: "Methods: ", options: { bold: true } }, { text: "grid search for tuning; bagging, boosting and stacking compared; SHAP for explanation; class-imbalance handling compared (SMOTE, class weights, cost-sensitive rule)." }],
    { x: 0.5, y: 4.5, w: 9, h: 0.65, fontSize: 14, color: "141A3C", valign: "top", margin: 0, isTextBox: true, objectName: "methods line" });

  // 11 Contributions
  s = content("Approach", "Expected contributions",
    "The aim is an honest picture rather than a headline number. We expect to show where copying the nurse falls short, where outcome-trained models help, and how a second-look alert might be used. The app lets a reader try the models on a single patient.");
  const ct = [["A", "Honest benchmark", "Triage models checked on a later year, with hospitals held out."],
    ["B", "Outcome ranking", "Direct comparison of nurse level and models on critical outcome and admission."],
    ["C", "Second-look alert", "A flag for Level 3-5 patients who may be at risk of a critical outcome."],
    ["D", "Working app", "A browser app that runs the exported models."]];
  ct.forEach((o, i) => {
    const x = 0.5 + (i % 2) * 4.6, y = 1.3 + Math.floor(i / 2) * 1.85;
    s.addShape("roundRect", { x, y, w: 4.4, h: 1.65, rectRadius: 0.08, fill: { color: "F3F4FD" }, line: { color: "F3F4FD", width: 0.75 }, objectName: "contribution card " + o[0] });
    iconCircle(s, C, x + 0.2, y + 0.2, 0.55, o[0]);
    s.addText(o[1], { x: x + 0.95, y: y + 0.2, w: 3.3, h: 0.55, fontSize: 18, bold: true, color: "141A3C", valign: "middle", margin: 0, isTextBox: true, objectName: "h" });
    s.addText(o[2], { x: x + 0.25, y: y + 0.9, w: 3.9, h: 0.65, fontSize: 14, color: "141A3C", valign: "top", margin: 0, isTextBox: true, objectName: "t" });
  });

  // 12 References
  pres.addSection({ title: "References" });
  s = content("References", "References",
    "These are the only sources cited in the deck, in numeric order.");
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

  // 13 Closing (dark)
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "CLOSING_DARK", sectionTitle: "Close" });
  s.addText("Next: method, results and the app", { placeholder: "title" });
  bullets(s, ["Two tasks: copy the nurse, and predict real outcomes", "Validated on a later year with whole hospitals held out", "Second deck covers method, results and the Triage Desk app"], 0.7, 1.8, 6.4, 2.4, { size: 18, gap: 12, color: "FFFFFF" });
  ["5563F5", "6F7BF7", "8993F9", "A3ABFB", "BDC3FC"].forEach((c, i) => {
    s.addShape("ellipse", { x: 8.0 + (i % 2) * 0.8, y: 1.8 + i * 0.55, w: 0.5, h: 0.5, fill: { color: c }, line: { color: c, width: 0 }, objectName: "level-dot " + (i + 1) });
  });
  s.addText("Thank you. Questions?", { x: 0.7, y: 4.4, w: 6, h: 0.5, fontFace: "Cambria", fontSize: 22, bold: true, color: "C7CCFB", margin: 0, isTextBox: true, objectName: "thanks" });
  s.addNotes("This closes the problem and literature part. The next deck presents the method and the results. Questions are welcome at this point.");

  await finish(pres, OUT);
  console.log("written", OUT);
})();
