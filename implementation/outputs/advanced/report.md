# Advanced analysis report

Labelled visits: 10,207. Critical outcome (critical care unit, operating room, cath lab, or death in ED/hospital): 415 visits. Hospital admission or transfer: 1510.

## Part 1: outcome-based validation

Out-of-fold predictions for all labelled visits (each visit predicted by a model that never saw it). Urgency score = expected level from the model's probabilities. AUC with bootstrap 95% CI.

| outcome | events | AUC nurse level | AUC model | difference (model - nurse) |
|---|---|---|---|---|
| critical outcome | 415 | 0.763 (0.741-0.783) | 0.778 (0.757-0.798) | +0.016 (-0.007 to +0.039) |
| hospital admission | 1510 | 0.730 (0.718-0.741) | 0.768 (0.755-0.780) | +0.038 (+0.025 to +0.052) |

Outcome rates when the model and the nurse disagree:

| group | outcome | visits | events | rate_% | ci_low_% | ci_high_% | national_weighted_rate_% |
|---|---|---|---|---|---|---|---|
| model MORE urgent than nurse | critical | 2242 | 70 | 3.100 | 2.500 | 3.900 | 3.500 |
| model MORE urgent than nurse | admitted | 2242 | 338 | 15.100 | 13.700 | 16.600 | 14.200 |
| model agrees | critical | 5449 | 235 | 4.300 | 3.800 | 4.900 | 4.100 |
| model agrees | admitted | 5449 | 823 | 15.100 | 14.200 | 16.100 | 12.600 |
| model LESS urgent than nurse | critical | 2516 | 110 | 4.400 | 3.600 | 5.200 | 4.800 |
| model LESS urgent than nurse | admitted | 2516 | 349 | 13.900 | 12.600 | 15.300 | 13.900 |

Patients the nurse placed at Level 3, by the model's level:

| nurse Level 3,  | outcome | visits | events | rate_% | ci_low_% | ci_high_% |
|---|---|---|---|---|---|---|
| model says 1-2 | critical | 1087 | 50 | 4.600 | 3.500 | 6.000 |
| model says 1-2 | admitted | 1087 | 268 | 24.700 | 22.200 | 27.300 |
| model says 3 | critical | 2759 | 102 | 3.700 | 3.100 | 4.500 |
| model says 3 | admitted | 2759 | 427 | 15.500 | 14.200 | 16.900 |
| model says 4-5 | critical | 1494 | 18 | 1.200 | 0.800 | 1.900 |
| model says 4-5 | admitted | 1494 | 93 | 6.200 | 5.100 | 7.600 |

Fisher exact test, 'model says 1-2' vs 'model says 3' within nurse Level 3: critical OR = 1.26, p = 0.2; admission OR = 1.79, p = 8.2e-11.

## Part 2: safety

Cost-sensitive decision: choose the level with the lowest expected cost, where under-triage by one level costs `w` and over-triage costs 1. `w` tuned on training out-of-fold predictions only (rule: lowest under-triage while losing at most 0.02 macro-F1). Chosen w = **1.75**.

| under_weight | macro_f1 | undertriage | overtriage | recall_L1 | recall_L2 |
|---|---|---|---|---|---|
| 1.000 | 0.401 | 0.224 | 0.203 | 0.126 | 0.457 |
| 1.250 | 0.397 | 0.190 | 0.244 | 0.135 | 0.516 |
| 1.500 | 0.389 | 0.163 | 0.278 | 0.135 | 0.560 |
| 1.750 | 0.378 | 0.141 | 0.309 | 0.135 | 0.593 |
| 2.000 | 0.372 | 0.125 | 0.338 | 0.144 | 0.624 |
| 2.500 | 0.347 | 0.101 | 0.395 | 0.162 | 0.668 |
| 3.000 | 0.324 | 0.085 | 0.437 | 0.189 | 0.696 |
| 4.000 | 0.296 | 0.059 | 0.502 | 0.225 | 0.765 |
| 5.000 | 0.266 | 0.047 | 0.550 | 0.234 | 0.802 |

Conformal prediction (class-conditional, target coverage 90% per level), test set:

| level | visits | coverage_% | mean_set_size | single_level_% |
|---|---|---|---|---|
| all | 2042 | 90.160 | 3.620 | 1.670 |
| 1 Immediate | 28 | 92.860 | 3.180 | 0.000 |
| 2 Emergent | 319 | 88.400 | 3.500 | 2.510 |
| 3 Urgent | 1068 | 90.450 | 3.670 | 1.590 |
| 4 Semi-urgent | 565 | 90.620 | 3.620 | 1.590 |
| 5 Non-urgent | 62 | 88.710 | 3.520 | 0.000 |

Prediction-set sizes on the test set: 1 level(s): 34, 2 level(s): 274, 3 level(s): 584, 4 level(s): 699, 5 level(s): 451

## Part 3: statistics

Test set (2,042 visits), bootstrap 95% CI (2000 resamples). 'national' = weighted by PATWT:

| method | macro_f1 | accuracy | undertriage | overtriage | recall_L1 | L1/L2 kept as L1/L2 | national macro_f1 (PATWT) | national undertriage (PATWT) |
|---|---|---|---|---|---|---|---|---|
| XGBoost (most likely level) | 0.383 (0.345-0.420) | 0.541 (0.517-0.562) | 0.262 (0.243-0.281) | 0.197 (0.180-0.214) | 0.107 (0.000-0.240) | 0.476 (0.424-0.530) | 0.402 | 0.256 |
| XGBoost cost-sensitive (under-triage x1.75) | 0.382 (0.339-0.426) | 0.551 (0.530-0.572) | 0.155 (0.139-0.170) | 0.293 (0.275-0.313) | 0.143 (0.031-0.286) | 0.539 (0.485-0.588) | 0.406 | 0.146 |
| Ordinal XGBoost (Frank & Hall) | 0.373 (0.334-0.415) | 0.526 (0.505-0.549) | 0.264 (0.245-0.283) | 0.210 (0.192-0.228) | 0.107 (0.000-0.238) | 0.516 (0.464-0.566) | 0.379 | 0.247 |
| Ordinal + cost-sensitive (x1.75) | 0.365 (0.327-0.406) | 0.544 (0.523-0.567) | 0.156 (0.140-0.172) | 0.300 (0.280-0.320) | 0.107 (0.000-0.235) | 0.576 (0.526-0.629) | 0.372 | 0.152 |

Paired comparisons on the same test visits:

| compared with XGBoost (most likely level) | McNemar: only baseline right / only this right | McNemar p | change in under-triage | change in macro-F1 |
|---|---|---|---|---|
| XGBoost cost-sensitive (under-triage x1.75) | 194 / 216 | 0.3 | -0.107 (-0.120 to -0.094) | -0.000 (-0.027 to +0.029) |
| Ordinal XGBoost (Frank & Hall) | 192 / 163 | 0.137 | +0.002 (-0.011 to +0.016) | -0.009 (-0.045 to +0.025) |
| Ordinal + cost-sensitive (x1.75) | 237 / 244 | 0.784 | -0.106 (-0.120 to -0.091) | -0.018 (-0.055 to +0.017) |

Repeated 5x5 stratified CV on the training set (macro-F1), Nadeau-Bengio corrected t-test vs XGBoost:

| model | macro_f1 mean | sd | 95% CI low | 95% CI high | XGBoost better? corrected t | p |
|---|---|---|---|---|---|---|
| Logistic Regression | 0.329 | 0.014 | 0.313 | 0.344 | 5.594 | 0.000 |
| Random Forest | 0.384 | 0.028 | 0.352 | 0.415 | 0.623 | 0.539 |
| XGBoost | 0.390 | 0.021 | 0.367 | 0.414 | nan | nan |
| Neural Network (MLP) | 0.334 | 0.014 | 0.319 | 0.350 | 4.039 | 0.001 |
