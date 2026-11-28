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
| Data | 144,101 ED visits, 99,241 with a recorded triage level |
| Development set | 2015-2021: 89,034 visits from 1,197 hospital-years |
| Test set | 2022: 10,207 visits from 147 hospitals, used once |
| Tuning | 5-fold cross-validation with whole hospitals held out |
| Model selection | lowest cross-validated log loss (XGBoost selected) |
| Confidence intervals | bootstrap that resamples whole hospitals |
| Inputs | 28 arrival-time features. Payment type, race/ethnicity, diagnoses and outcomes are never inputs |

## Results on the 2022 test set

Agreement with the triage nurse (95% CI):

| XGBoost decision | Weighted kappa | Under-triage | Over-triage | Level 1 found | Level 1-2 kept as 1-2 |
|---|---|---|---|---|---|
| Most likely level | 0.455 (0.430-0.480) | 23.1% | 16.2% | 12.2% | 25.7% |
| Cost-sensitive level (under-triage counted 2x) | 0.402 (0.376-0.425) | 13.3% | 28.1% | 13.7% | 43.9% |

Ranking patients by outcome (AUC, 95% CI):

| Score | Critical outcome (415) | Hospital admission (1,510) |
|---|---|---|
| Nurse triage level | 0.763 (0.738-0.791) | 0.730 (0.715-0.745) |
| Triage model, predicted level | 0.684 (0.664-0.706) | 0.670 (0.658-0.681) |
| Outcome model trained on arrival data | 0.814 (0.788-0.842) | 0.825 (0.813-0.838) |
| Outcome model + nurse level | 0.842 (0.820-0.867) | 0.844 (0.833-0.856) |

What this shows:

- **Arrival data reproduces nurse triage only moderately.** Reason for visit carries most of the signal;
  removing vital signs costs little. The model finds about 1 in 8 Level 1 patients.
- **A model that copies the nurse does not beat the nurse.** Its level ranks outcomes worse than the nurse's own level.
- **A model trained on outcomes does add information.** It ranks critical outcome and admission better than the
  nurse's level, and best when combined with it. Among patients the nurse placed at Level 3, the top third by
  model risk were admitted 29.7% of the time against 3.8% for the bottom third.
- **Lower under-triage is a trade, not a free gain.** The cost-sensitive rule cuts under-triage by 10 points and
  raises over-triage by 12.
- **Probabilities are well calibrated** on the later year (expected calibration error 0.01).
- **Pooling years helps.** Training on 2021 alone gives kappa 0.35; on 2015-2021, 0.40.
- **Validation choice matters.** Random folds overstate macro-F1 (0.383) against hospital-held-out folds (0.370).

Full tables, including fairness by age, sex, race/ethnicity and payer, are in `outputs/analysis/report.md`.

## Repository layout

```
triage/
  data.py          download the CDC files, pool the columns used -> data/pooled.csv.gz
  features.py      decode NHAMCS codes, build the 28 features, labels and outcomes
  modeling.py      pipelines, the four models, metrics, decision rule, cluster bootstrap
  train.py         hospital-held-out tuning, model selection, 2022 test
  analysis.py      cohort, calibration, outcome models, fairness, robustness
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
python -m triage.train         # ~12 min tune, select, test on 2022
python -m triage.analysis      # ~12 min validation report
python -m triage.export_ui     # ~1 min  models for the browser UI
python -m pytest               # unit tests
node tests/ui_parity.js        # browser code must match Python
```

All randomness uses seed 42. The UI is a static page: serve the `ui/` folder with any web server
(`python -m http.server --directory ui`) and open it.

## Methods in brief

- **Codes decoded from the codebook:** -9 blank -> missing; -8 unknown and -7 not applicable kept as their own
  categories; 998 (Doppler pulse) -> missing plus a flag; temperature stored x10.
- **Features:** age, arrival hour and day, arrival mode, six vital signs, pain, shock index, age-adjusted ESI
  danger-zone flags, counts of missing vitals, first and second reason for visit, recent-visit history.
- **Models:** Logistic Regression, Random Forest, XGBoost, MLP, against an always-Level-3 baseline. No class
  weights: models give honest probabilities and the decision rule handles the cost of under-triage.
- **Decision rule:** expected-cost level; the under-triage weight is the one with the lowest under-triage that
  keeps over-triage within 35% on development data.
- **Outcome models:** the same features and algorithm, trained to predict critical outcome (critical care,
  operating room, cath lab or death) and hospital admission.

## Limitations

- 31% of visits have no recorded triage level and are excluded; in 2022, 41 of 188 hospitals recorded none at all.
- Triage labels reflect each hospital's habits; in 2022, 67 of the 115 larger hospitals never assigned Level 1.
- Hospital codes are not linkable across years, so a hospital sampled in two years counts as two.
- Arrival data only: no free-text triage notes, no repeated vital signs.
- US survey data; local validation is required before any use elsewhere.

## Data source

National Center for Health Statistics, *National Hospital Ambulatory Medical Care Survey: Emergency
Department Public Use Data Files*, 2015-2022 (public use).
