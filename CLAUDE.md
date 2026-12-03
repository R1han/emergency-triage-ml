# Project guide: Emergency Triage Priority Prediction

Context for an assistant session working in this repository. Read this first, then `README.md` for the
results and `outputs/analysis/report.md` for every number.

## What this project is

An M.Tech machine-learning study on the CDC NHAMCS Emergency Department public-use files, 2015-2022
(144,101 visits). It asks two questions, using only information known when a patient arrives:

1. **Task 1:** can a model reproduce the nurse's five-level triage decision (1 Immediate ... 5 Non-urgent)?
2. **Task 2:** can the same information predict what happens to the patient: a critical outcome (critical
   care, operating room, cath lab or death) or hospital admission?

The honest answer, which every document in `docs/` is built around: arrival data reproduces nurse triage
only moderately; a model that copies the nurse ranks outcomes worse than the nurse; a model trained on
outcomes ranks them better than the nurse's level, and best combined with it. A "second-look alert" turns
that into a use: flag high-risk patients among those the nurse placed at Level 3-5.

## Set up and run

Python 3.11. Node 18+ for the browser tests and the document generators.

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m triage            # whole study, about 70 minutes; downloads the CDC files on first run
```

Individual steps, in order (each reads what the previous one wrote):

| Step | Command | Writes |
|---|---|---|
| Data | `python -m triage.data` | `data/pooled.csv.gz` (git-ignored) |
| Task 1 | `python -m triage.train` | `outputs/model_comparison.csv`, `selection.json`, `probabilities.npz` |
| Task 2 | `python -m triage.outcomes` | `outputs/outcome_selection.json`, `outcome_probabilities.npz` |
| Validation | `python -m triage.analysis` | `outputs/analysis/*.csv`, `*.png`, `report.md` |
| Experiments | `python -m triage.experiments` | `outputs/analysis/experiment_*.csv` |
| Figures | `python -m triage.figures` | `docs/figures/*.png` |
| App export | `python -m triage.export_ui` | `ui/model.json`, `ui/parity.json` |

Checks, run all three before calling anything done:

```bash
.venv/bin/python -m pytest          # 15 unit tests
node tests/ui_parity.js             # browser math must equal Python on 200 real visits
node tests/ui_wizard.js             # the app's form, step and alert logic
```

If pytest fails at start-up with an unrelated plugin error, run it with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`.

## Where things live

```
triage/data.py         download and pool the CDC files; rfv_names() gives reason-for-visit names
triage/features.py     decode survey codes, build features, labels, outcomes. FEATURES is the input list
triage/modeling.py     pipelines, the four models, metrics, decision rule, bootstraps, recalibration
triage/train.py        Task 1: tuning with hospitals held out, selection, 2022 test
triage/outcomes.py     Task 2: outcome models on all visits, recalibrated on the two latest years
triage/analysis.py     every table in the report
triage/experiments.py  ideas that were tested, adopted or not
triage/figures.py      figures for the paper, report and decks
triage/export_ui.py    models -> JSON for the browser
ui/                    the app: index.html (page), triage.js (features + model in the browser), model.json
tests/                 test_triage.py, ui_parity.js, ui_wizard.js
docs/                  paper, report, decks, figures; docs/build/ holds their generators
outputs/               results. outputs/analysis/report.md is the source of truth for numbers
```

## Rules that must not be broken

These are what make the results trustworthy. Changing any of them changes what the study claims.

- **2022 is the test year and is used once.** Never tune, select or choose a threshold on it. All choices
  are made on 2015-2021.
- **Whole hospitals are held out** in every cross-validation (`train.hospital_folds`). Do not use random
  folds for anything that is reported.
- **Confidence intervals resample hospitals** (`modeling.cluster_bootstrap`), not single visits.
- **Inputs are arrival-time only.** Never add payment type, race or ethnicity, diagnoses, tests, medications
  or outcomes as inputs. `tests/test_triage.py::test_no_forbidden_inputs` guards this.
- **No class weights and no SMOTE.** Both were tested and damage calibration. Models give honest probabilities; the cost of under-triage is applied afterwards by
  `modeling.cost_sensitive_predict`.
- **Tree models get a sparse matrix that still stores real zeros** (age 0, pain 0). XGBoost treats empty
  cells of a sparse matrix as missing, so do not change `make_pipeline` without keeping this.
- **The browser must equal Python.** `ui/triage.js` is a hand-written copy of `features.py` plus a tree
  walker. Any change to features or preprocessing must be made in both, then re-exported and checked with
  `node tests/ui_parity.js`.
- **Take numbers from `outputs/`, never from memory or from an older document.**

## What to rerun after a change

| You changed | Rerun |
|---|---|
| `features.py`, `modeling.py` pipeline, `data.COLUMNS` | everything: `python -m triage` (and mirror the change in `ui/triage.js`) |
| Task 1 models or grid in `modeling.MODELS` | train, analysis, experiments, figures, export_ui |
| `outcomes.py` | outcomes, analysis, experiments, figures, export_ui |
| `analysis.py` only | analysis, figures, export_ui |
| `ui/index.html` only | nothing; reload the page |
| any result number | the documents (below) and the results tables in `README.md` |

## The documents

Generators are in `docs/build/`. The text and tables are written by hand inside them with the numbers typed
in, so when results change, update the numbers there from `outputs/analysis/report.md` and rebuild.

```bash
cd docs/build && npm install         # once
npm run paper                        # docs/Emergency_Triage_IEEE_Paper.docx
npm run report                       # docs/Project_Implementation_Report.docx
npm run decks                        # the two Triage_Study_*.pptx decks
cd .. && soffice --headless --convert-to pdf Emergency_Triage_IEEE_Paper.docx Project_Implementation_Report.docx
```

- `paper.js`: IEEE two-column conference layout. Sections alternate one and two columns so wide figures
  span the page.
- `report.js`: the implementation report.
- `deck_lib.js`: theme, layouts and helpers shared by `deck1.js` and `deck2.js`. Change `THEME` to restyle
  both decks.
- The two older decks in `docs/` (`Triage_Problem_Objectives_Literature.pptx`,
  `Emergency_Triage_Project_Presentation.pptx`) describe the first, single-year version. They are kept for
  reference and are not regenerated.

Still to do by hand: replace the placeholders `[Author name]`, `[Roll number]`, `[Guide name]`,
`[Department]`, `[Institute]`, and check every reference against its source before submission.

## The app

A static page: `python -m http.server --directory ui`, then open it. Four views (Assess a patient,
Performance, Second-look alert, About the study). "Assess" is a five-step wizard ending in a review step
and a result with a live alert. Light theme, desktop layout only.

- Form answers become a raw survey-coded visit in `Triage.toRaw`, then features in `Triage.buildFeatures`,
  then predictions in `Triage.predict`. Keep that order: it is why the app decodes inputs exactly like the
  training data.
- The numbers on the Performance, Alert and About views come from `model.json` (`results`), written by
  `export_ui.py` from `outputs/analysis`. Do not type numbers into `index.html`.

## Already tested: do not repeat without a new reason

Recorded in `triage/experiments.py` and `outputs/analysis/experiment_*.csv`, all on development data with
hospitals held out (the alert cut-offs and conformal sets are in `triage/analysis.py`).

- **Adopted:** the words of the reason-for-visit names as inputs; recalibrating outcome risks on the two
  latest development years.
- **Not adopted, no gain:** a children-only model; age-relative vital signs; a model for patients 65 and
  over; blood-pressure-derived inputs; hospital region and month as inputs; wider hyperparameter search;
  weighting recent years more; training on the latest three years only; recalibrating on a single year;
  age-specific alert cut-offs; conformal prediction sets (valid but too wide to be useful); SMOTE and class
  weights for the rare triage levels (`experiment_imbalance.csv`). An ordinal
  model was tried in the first, single-year version of the project and gave no gain.

## Models compared

Task 1 compares a linear model, bagging (random forest), boosting (XGBoost), a neural network and a stacked
ensemble of the four (`modeling.stack`), all tuned by grid search. Stacking is slightly best, but XGBoost is the
model that is analysed further and exported to the app, because the app can only run tree models. If that
changes, `export_ui.py` and `ui/triage.js` must learn to run the other models too.

## Known limits

- About a third of visits have no recorded triage level; many hospitals never assign Level 1.
- Level 1 is rarely found (about 12%).
- Ranking is weakest for patients 65 and over.
- Critical outcomes became more common from 2020, so risks drift and need recalibration.
- US survey data, abstracted from records. Not validated in a live department. Not for clinical use.

## Working conventions

- Write for examiners: plain words, short sentences, every claim backed by a number from `outputs/`.
- Report negative results as plainly as positive ones.
- Keep changes small and test them. A bug fix starts with a failing test.
- Work on a branch and commit locally; do not rewrite pushed history.
- Commit messages describe the change only. Do not add tool or assistant attribution lines.
