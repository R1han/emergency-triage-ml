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
| Inputs | 51 features known at arrival, including medical history. Payment type, race/ethnicity, diagnoses and outcomes are never inputs |

## Results on the 2022 test set

**Task 1: agreement with the triage nurse** (95% CI)

| XGBoost decision | Weighted kappa | Under-triage | Over-triage | Level 1 found | Level 1-2 kept as 1-2 |
|---|---|---|---|---|---|
| Most likely level | 0.463 (0.436-0.488) | 23.1% | 16.1% | 10.1% | 26.8% |
| Cost-sensitive level (under-triage counted 2x) | 0.410 (0.384-0.434) | 13.0% | 28.1% | 12.2% | 45.1% |

**Task 2: ranking patients by outcome** (AUC, 95% CI, visits with a triage level)

| Score | Critical outcome (415) | Hospital admission (1,510) |
|---|---|---|
| Nurse triage level | 0.763 (0.738-0.791) | 0.730 (0.715-0.745) |
| Triage model, predicted level | 0.702 (0.680-0.725) | 0.683 (0.671-0.693) |
| Outcome model without medical history | 0.826 (0.803-0.852) | 0.825 (0.813-0.838) |
| Outcome model | 0.838 (0.816-0.862) | 0.841 (0.829-0.854) |
| Outcome model + nurse level | 0.858 (0.838-0.880) | 0.856 (0.844-0.868) |

On all 16,025 visits of 2022, with or without a triage level, the outcome model reaches 0.849 (critical) and 0.834 (admission).

**Second-look alert.** 185 of the 415 patients with a critical outcome were given Level 3-5 by the nurse.
Flagging the highest-risk Level 3-5 patients, with cut-offs fixed on earlier years:

| Alerts per 100 Level 3-5 patients | Critical patients caught | Alerts that are critical |
|---|---|---|
| 5.8 | 32% (25-41%) | 12% |
| 11.7 | 50% (41-59%) | 9% |
| 23.6 | 75% (67-82%) | 7% |

What this shows:

- **Arrival data reproduces nurse triage only moderately.** Reason for visit carries most of the signal;
  removing vital signs costs little. The model finds about 1 in 10 Level 1 patients, although its probabilities
  rank them well (AUC 0.80 for Level 1, 0.82 for Level 1-2): the information is there, the level cut-offs are hard to hit.
- **A model that copies the nurse does not beat the nurse.** Its level ranks outcomes worse than the nurse's own level.
- **A model trained on outcomes adds information the nurse's level does not carry**, and the two together are best.
  On the decision curve it gives more net benefit than acting on nurse Level 1-2 at risk thresholds of 2%, 5%, 10% and 20%.
- **Lower under-triage is a trade, not a free gain.** The cost-sensitive rule cuts under-triage by 10 points and
  raises over-triage by 12.
- **Triage-level probabilities are well calibrated** on the later year (expected calibration error 0.01).
- **Ranking holds year by year; the risk level drifts.** Training on all earlier years and testing on each of 2018-2022
  gives critical-outcome AUC 0.85-0.87 and kappa 0.42-0.46. But critical outcomes rose from 2.1-2.8% of visits in
  2015-2019 to 3.2-4.1% from 2020, so the critical-outcome risk runs low in 2020 (observed/expected 1.35) and 2022 (1.22).
  Recalibrating on the latest year helped in some years and hurt in others, so it is not used; a deployment needs local
  recalibration and monitoring.
- **One all-ages model serves children as well as adults.** For under-18s the critical-outcome AUC is 0.85-0.86; a
  children-only model and age-relative inputs were tested and were no better.
- **Ranking is hardest among patients 65 and over** (critical-outcome AUC 0.75 in 2022; 0.82 at 65-74 falling to 0.74 at 85
  and over on development data). A 65-and-over-only model, blood-pressure-derived inputs, a third reason for visit and
  hospital region and month were tested; none moved it by more than 0.004. Their common complaints (shortness of breath,
  chest pain, abdominal pain) need tests done after arrival to tell apart. The alert still works for them: with one
  cut-off for everyone it catches 59% of their missed critical cases, at the same precision as for younger adults
  (9% of alerts are critical), but it fires for 32 in 100 of them against 9 in 100 adults under 65. Age-specific
  cut-offs were tested and are not used: giving every age group the same alert rate catches 40% of missed critical
  cases instead of 50% for the same number of alerts, and capping alerts for older patients does no better than
  raising the single cut-off.
- **More years help.** Training on 2021 alone gives kappa 0.35; on 2015-2021, 0.41.
- **Validation choice matters.** Random folds give a rosier picture than hospital-held-out folds.

Full tables, including fairness by age, sex, race/ethnicity and payer, feature attribution and ablations, are in
`outputs/analysis/report.md`.

## Repository layout

```
triage/
  data.py          download the CDC files, pool the columns used -> data/pooled.csv.gz
  features.py      decode NHAMCS codes, build the features, labels and outcomes
  modeling.py      pipelines, the four models, metrics, decision rule, cluster bootstrap
  train.py         task 1: hospital-held-out tuning, model selection, 2022 test
  outcomes.py      task 2: outcome models trained on all visits
  analysis.py      cohort, calibration, outcome comparison, alert, fairness, robustness
  experiments.py   ideas tested and not adopted (children-only and over-65 variants, yearly recalibration)
  export_ui.py     export the selected models as JSON for the browser UI
ui/                browser UI (index.html, triage.js, model.json)
tests/             unit tests and the browser-vs-Python parity check
outputs/           results; outputs/analysis/report.md is the full report
docs/              CDC documentation, earlier implementation report and presentations
```

## How to run

Python 3.11 and, for the parity check, Node 18+.

```bash
pip install -r requirements.txt
python -m triage.data          # ~1 min  download 2015-2022 from the CDC, build the pooled file
python -m triage.train         # ~16 min task 1: tune, select, test on 2022
python -m triage.outcomes      # ~7 min  task 2: outcome models
python -m triage.analysis      # ~18 min validation report
python -m triage.experiments   # ~7 min  the negative-result experiments
python -m triage.export_ui     # ~1 min  models for the browser UI
python -m pytest               # unit tests
node tests/ui_parity.js        # browser code must match Python
```

`python -m triage` runs the first six steps in order. All randomness uses seed 42. The UI is a static page: serve the `ui/` folder with any web server
(`python -m http.server --directory ui`) and open it.

## Methods in brief

- **Codes decoded from the codebook:** -9 blank -> missing; -8 unknown and -7 not applicable kept as their own
  categories; 998 (Doppler pulse) -> missing plus a flag; temperature stored x10.
- **Features:** age, arrival hour and day, arrival mode, six vital signs, pain, shock index, age-adjusted ESI
  danger-zone flags, counts of missing vitals, first and second reason for visit, recent-visit history, and 22
  medical-history conditions.
- **Models:** Logistic Regression, Random Forest, XGBoost, MLP, against an always-Level-3 baseline. No class
  weights: models give honest probabilities and the decision rule handles the cost of under-triage.
- **Decision rule:** expected-cost level; the under-triage weight is the one with the lowest under-triage that
  keeps over-triage within 35% on development data.
- **Outcome models:** XGBoost on all visits, with or without a triage level. Critical outcome = critical care,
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
