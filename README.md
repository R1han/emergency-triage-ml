# Emergency Triage Priority Prediction using Machine Learning

M.Tech CSE project. Predicts the emergency department triage level
(**1 Immediate, 2 Emergent, 3 Urgent, 4 Semi-urgent, 5 Non-urgent**) from information available
when a patient arrives, using the CDC NHAMCS 2022 Emergency Department public-use file.

> Research prototype for decision support only. It is not a medical device and must not be used
> for real clinical decisions.

## Results at a glance

| | |
|---|---|
| Data | 16,025 ED visits; 10,207 with a valid triage level; 25 arrival-time features |
| Best model | XGBoost with class weights (repeated-CV macro-F1 0.39, tied with Random Forest) |
| Test set (2,042 visits) | accuracy 54%, macro-F1 0.38, weighted kappa 0.45 |
| Outcome check | ranks hospital admission better than the nurse's level (AUC 0.768 vs 0.730) |
| Safety rule | cost-sensitive decision cuts under-triage from 26% to 15% with no loss in macro-F1 |

## Repository layout

```
ed2022_sas.csv                        CDC NHAMCS 2022 ED public-use data
documenationml.pdf                    CDC codebook / documentation
implementation/
  prepare_data.py                     load data, decode NHAMCS codes (-9/-8/-7/998), build features
  train_models.py                     split, train and compare 4 models, evaluate, explain
  advanced_analysis.py                outcome validation, safety methods, statistics
  build_rfv_labels.py                 reason-for-visit names from the CDC PDF (for the app)
  streamlit_app.py                    web app
  models/                             trained model and safety settings
  outputs/                            metrics, charts, advanced/report.md
Triage_Problem_Objectives_Literature.pptx   presentation
Project_Implementation_Report.pdf           implementation report (methods and rationale)
```

## How to run

Python 3.10+.

```bash
cd implementation
pip install -r requirements.txt
python prepare_data.py          # ~5 s   data check and missing-value report
python train_models.py          # ~1 min train, compare, evaluate, save model
python advanced_analysis.py     # ~6 min outcome check, safety, statistics
python -m streamlit run streamlit_app.py   # app at http://localhost:8501
```

The trained model is included, so the app runs without retraining. All randomness uses seed 42.

## Methods

- **Missing values decoded from the codebook:** -9 blank -> missing; -8 unknown and -7 not applicable kept
  as their own categories; 998 (Doppler pulse) -> missing plus a flag; temperature stored x10.
- **Arrival-time features only** (no diagnoses, tests or outcomes), to avoid target leakage.
- **Models:** Logistic Regression, Random Forest, XGBoost, MLP, against an always-Level-3 baseline;
  class weights for the imbalance; 5-fold CV tuning on macro-F1; test set used once.
- **Validation:** comparison with real outcomes (admission, ICU, OR, death), cost-sensitive decisions,
  ordinal model, conformal prediction sets, bootstrap CIs, repeated CV with a corrected t-test,
  survey-weighted (PATWT) estimates.

See `Project_Implementation_Report.pdf` for the full explanation of each choice.

## Data source

National Center for Health Statistics, *National Hospital Ambulatory Medical Care Survey: 2022
Emergency Department Public Use Data File* (public use).
