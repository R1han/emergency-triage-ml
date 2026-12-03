# Emergency Triage Priority Prediction using Machine Learning

M.Tech CSE project. Asks how far information available when a patient arrives can reproduce the
emergency department triage level (**1 Immediate, 2 Emergent, 3 Urgent, 4 Semi-urgent, 5 Non-urgent**),
and whether the same information predicts what happens to the patient. Data: CDC NHAMCS Emergency
Department public-use files, 2015-2022.

> Research prototype for decision support only. It is not a medical device and must not be used
> for real clinical decisions.

## Study design

| | |
|---|---|
| Data | 144,101 ED visits; 99,241 with a recorded triage level |
| Development set | 2015-2021: 128,076 visits (89,034 with a triage level) from 1,197 hospital-years |
| Test set | 2022: 16,025 visits (10,207 with a triage level) from 188 hospitals, used once |
| Two tasks | (1) reproduce the nurse's triage level; (2) predict critical outcome and hospital admission |
| Tuning | 5-fold cross-validation with whole hospitals held out; selection by log loss (XGBoost) |
| Confidence intervals | bootstrap that resamples whole hospitals |
| Inputs | 51 features known at arrival, including medical history, plus the words of the reason-for-visit names. Payment type, race/ethnicity, diagnoses and outcomes are never inputs |

## Results on the 2022 test set

**Task 1: agreement with the triage nurse** (95% CI)

| XGBoost decision | Weighted kappa | Under-triage | Over-triage | Level 1 found | Level 1-2 kept as 1-2 |
|---|---|---|---|---|---|
| Most likely level | 0.460 (0.433-0.487) | 22.9% | 16.0% | 12.2% | 26.5% |
| Cost-sensitive level (under-triage counted 2x) | 0.414 (0.388-0.439) | 13.2% | 27.9% | 12.9% | 44.4% |

Model families compared for Task 1, each tuned by grid search with hospitals held out:

| Model | Family | CV log loss | Test log loss | Weighted kappa |
|---|---|---|---|---|
| Logistic regression | linear | 0.982 | 0.934 | 0.462 |
| Random forest | bagging | 0.985 | 0.943 | 0.424 |
| XGBoost | boosting | 0.971 | 0.924 | 0.460 |
| Neural network (MLP) | neural network | 0.983 | 0.937 | 0.460 |
| Stacking (all four) | stacking | 0.966 | 0.918 | 0.478 (0.450-0.506) |

Stacking is slightly best. XGBoost is the single model used for the further analyses and in the app, which runs
tree models in the browser.

**Task 2: ranking patients by outcome** (AUC, 95% CI, visits with a triage level)

| Score | Critical outcome (415) | Hospital admission (1,510) |
|---|---|---|
| Nurse triage level | 0.763 (0.738-0.791) | 0.730 (0.715-0.745) |
| Triage model, predicted level | 0.699 (0.678-0.721) | 0.681 (0.669-0.693) |
| Outcome model without medical history | 0.830 (0.806-0.854) | 0.833 (0.821-0.846) |
| Outcome model | 0.846 (0.826-0.869) | 0.845 (0.833-0.858) |
| Outcome model + nurse level | 0.865 (0.844-0.886) | 0.857 (0.845-0.868) |

On all 16,025 visits of 2022, with or without a triage level, the outcome model reaches 0.855 (critical) and 0.839 (admission).

**Second-look alert.** 185 of the 415 patients with a critical outcome were given Level 3-5 by the nurse.
Flagging the highest-risk Level 3-5 patients, with cut-offs fixed on earlier years:

| Alerts per 100 Level 3-5 patients | Critical patients caught | Alerts that are critical |
|---|---|---|
| 6.0 | 34% (24-43%) | 12% |
| 12.1 | 52% (44-61%) | 10% |
| 24.0 | 75% (66-82%) | 7% |

What this shows:

- **Arrival data reproduces nurse triage only moderately.** Reason for visit carries most of the signal;
  removing vital signs costs little. The model finds about 1 in 8 Level 1 patients, although its probabilities
  rank them well (AUC 0.82 for Level 1 and for Level 1-2): the information is there, the level cut-offs are hard to hit.
- **A model that copies the nurse does not beat the nurse.** Its level ranks outcomes worse than the nurse's own level.
- **A model trained on outcomes adds information the nurse's level does not carry**, and the two together are best.
  On the decision curve it gives more net benefit than acting on nurse Level 1-2 at risk thresholds of 2%, 5%, 10% and 20%.
- **Lower under-triage is a trade, not a free gain.** The cost-sensitive rule cuts under-triage by 10 points and
  raises over-triage by 12.
- **Triage-level probabilities are well calibrated** on the later year (expected calibration error 0.01).
- **Ranking holds year by year; the size of the risk drifts.** Training on all earlier years and testing on each of
  2018-2022 gives critical-outcome AUC 0.85-0.87 and kappa 0.43-0.47. Critical outcomes rose from 2.1-2.8% of visits in
  2015-2019 to 3.2-4.1% from 2020, so the risk as trained runs low in 2022 (observed/predicted 1.23). The outcome risks are
  therefore recalibrated on the two most recent development years, which brings that ratio to 1.06 (admission: 1.06 to
  1.00). Recalibrating on a single year was tested and was unstable. Any deployment still needs local recalibration
  and monitoring.
- **It holds with a whole region held out.** Training without one US census region and testing on it in 2022 gives
  critical-outcome AUC 0.80-0.88, within 0.02 of a model that saw every region. Calibration varies more by region.
- **Weighted to the national population** with survey-design intervals: critical-outcome AUC 0.862 (0.844-0.880),
  admission 0.843 (0.827-0.859), kappa 0.486 (0.456-0.514).
- **One all-ages model serves children as well as adults.** For under-18s the critical-outcome AUC is 0.86; a
  children-only model and age-relative inputs were tested and were no better.
- **Ranking is hardest among patients 65 and over** (critical-outcome AUC 0.77 in 2022; 0.82 at 65-74 falling to 0.76 at 85
  and over on development data). A 65-and-over-only model, blood-pressure-derived inputs, a third reason for visit and
  hospital region and month were tested; none helped. Their common complaints (shortness of breath, chest pain,
  abdominal pain) need tests done after arrival to tell apart. The alert still works for them: with one cut-off for
  everyone it catches 70% of their missed critical cases, at the same precision as for younger adults (10% of alerts
  are critical), but it fires for 36 in 100 of them against 8 in 100 adults under 65. Age-specific cut-offs were tested
  and are not used: giving every age group the same alert rate catches 42% of missed critical cases instead of 52% for
  the same number of alerts.
- **The words of the reason-for-visit names help.** The survey has no free text; using the words of the coded reasons'
  names lifts held-out critical-outcome AUC from 0.861 to 0.867 and kappa from 0.442 to 0.455.
- **SMOTE is not needed.** For the rare levels, SMOTE inside the training folds lifts Level 1 detection from 10.6% to
  11.6% and nearly triples the calibration error (0.009 to 0.025). Class weights find 26% of Level 1 patients but push
  the calibration error to 0.062 and raise both under- and over-triage. The project keeps honest probabilities and
  applies the cost of under-triage when the level is chosen.
- **SHAP explains the models.** The attribution table and the summary plot (`docs/figures/fig_shap_summary.png`) use
  SHAP values; age, the number of chronic conditions and arrival by ambulance lead for critical outcome.
- **More years help.** Training on 2021 alone gives kappa 0.39; on 2015-2021, 0.41.
- **Validation choice matters.** Random folds give a rosier picture than hospital-held-out folds (kappa 0.461 against 0.455).

Full tables, including fairness by age, sex, race/ethnicity and payer, feature attribution and ablations, are in
`outputs/analysis/report.md`.

## Documents

In `docs/`:

- `Emergency_Triage_IEEE_Paper.docx` / `.pdf`: the research paper, IEEE conference layout
- `Project_Implementation_Report.docx` / `.pdf`: what was built, how, and why
- `Triage_Study_Problem_Objectives_Literature.pptx` and `Triage_Study_Method_Results_App.pptx`: the decks for this study
- `figures/`: the figures used in all of the above, drawn by `python -m triage.figures`
- `build/`: the scripts that generate the paper, report and decks (`npm install`, then `npm run all`)
- `Triage_Problem_Objectives_Literature.pptx` and `Emergency_Triage_Project_Presentation.pptx`: the earlier decks,
  which describe the first, single-year version of the project and are kept for reference

## Repository layout

```
triage/
  data.py          download the CDC files, pool the columns used -> data/pooled.csv.gz
  features.py      decode NHAMCS codes, build the features, labels and outcomes
  modeling.py      pipelines, the four models, metrics, decision rule, bootstraps
  train.py         task 1: hospital-held-out tuning, model selection, 2022 test
  outcomes.py      task 2: outcome models trained on all visits, recalibrated on recent years
  analysis.py      cohort, calibration, outcome comparison, alert, fairness, robustness
  experiments.py   every idea tested, adopted or not, so each result can be reproduced
  figures.py       publication figures -> docs/figures
  export_ui.py     export the selected models as JSON for the browser UI
ui/                browser app (index.html, triage.js, model.json)
tests/             unit tests, browser-vs-Python parity check, wizard logic test
outputs/           results; outputs/analysis/report.md is the full report
docs/              paper, report, decks, figures, CDC documentation
```

## How to run

Python 3.11 and, for the two browser-logic tests, Node 18+.

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
python -m triage.data          # ~1 min  download 2015-2022 from the CDC, build the pooled file
python -m triage.train         # ~15 min task 1: tune, select, test on 2022
python -m triage.outcomes      # ~4 min  task 2: outcome models
python -m triage.analysis      # ~10 min validation report
python -m triage.experiments   # ~35 min the ideas tested, including SMOTE
python -m triage.figures       # figures for the paper, report and decks
python -m triage.export_ui     # ~1 min  models for the browser app
python -m pytest               # unit tests
node tests/ui_parity.js        # browser code must match Python
node tests/ui_wizard.js        # the app's form and alert logic
```

`python -m triage` runs the first seven steps in order (about 70 minutes). All randomness uses seed 42.
The app is a static page with a five-step patient wizard, a review step and a live second-look alert: serve the
`ui/` folder with any web server (`python -m http.server --directory ui`) and open it.

## Methods in brief

- **Codes decoded from the codebook:** -9 blank -> missing; -8 unknown and -7 not applicable kept as their own
  categories; 998 (Doppler pulse) -> missing plus a flag; temperature stored x10.
- **Features:** age, arrival hour and day, arrival mode, six vital signs, pain, shock index, age-adjusted ESI
  danger-zone flags, counts of missing vitals, first and second reason for visit, recent-visit history, 22
  medical-history conditions, and the words of the reason names (one input per frequent word).
- **Models:** Logistic Regression, Random Forest, XGBoost, MLP, against an always-Level-3 baseline. No class
  weights: models give honest probabilities and the decision rule handles the cost of under-triage.
- **Decision rule:** expected-cost level; the under-triage weight is the one with the lowest under-triage that
  keeps over-triage within 35% on development data.
- **Outcome models:** XGBoost on all visits, with or without a triage level, recalibrated on the two latest development years. Critical outcome = critical care,
  operating room, cath lab or death; admission = admission, observation unit or transfer.

## Limitations

- 31% of visits have no recorded triage level, so task 1 excludes them; in 2022, 41 of 188 hospitals recorded none at all.
- Triage labels reflect each hospital's habits; in 2022, 67 of the 115 larger hospitals never assigned Level 1.
- Medical history is abstracted from the whole chart, so a condition first found during the visit could appear.
  Results are reported with and without it.
- Hospital codes are not linkable across years, so a hospital sampled in two years counts as two.
- Arrival data only: no free-text triage notes, no repeated vital signs.
- US survey data; local validation is required before any use elsewhere.

## Data source

National Center for Health Statistics, *National Hospital Ambulatory Medical Care Survey: Emergency
Department Public Use Data Files*, 2015-2022 (public use).
