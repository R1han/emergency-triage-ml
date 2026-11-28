# Analysis report

Selected model: **XGBoost** {"max_depth": 6, "learning_rate": 0.1}. Development set 2015-2021 (89,034 visits), test set 2022 (10,207 visits, 147 hospitals). All confidence intervals resample whole hospitals (1,000 replicates).

## 1 Cohort

| YEAR | visits | labelled | labelled_% | L1_% | L2_% | L3_% | L4_% | L5_% | critical_% (all visits) | admitted_% (all visits) |
|---|---|---|---|---|---|---|---|---|---|---|
| 2015 | 21061 | 15093 | 71.700 | 1.400 | 10.500 | 43.800 | 37.400 | 6.900 | 2.100 | 10.500 |
| 2016 | 19467 | 13814 | 71.000 | 0.800 | 11.100 | 47.200 | 34.700 | 6.200 | 2.300 | 10.000 |
| 2017 | 16709 | 12210 | 73.100 | 1.200 | 12.600 | 47.200 | 33.600 | 5.500 | 2.400 | 11.600 |
| 2018 | 20291 | 14203 | 70.000 | 1.300 | 14.000 | 49.000 | 30.800 | 5.000 | 2.800 | 13.700 |
| 2019 | 19481 | 13595 | 69.800 | 1.500 | 13.800 | 50.600 | 30.000 | 4.100 | 2.500 | 12.600 |
| 2020 | 14860 | 9624 | 64.800 | 1.000 | 15.500 | 51.600 | 27.600 | 4.200 | 4.100 | 14.900 |
| 2021 | 16207 | 10495 | 64.800 | 2.200 | 15.700 | 51.700 | 26.400 | 4.000 | 3.200 | 14.500 |
| 2022 | 16025 | 10207 | 63.700 | 1.400 | 15.600 | 52.300 | 27.700 | 3.000 | 3.700 | 14.500 |

Visits without a usable triage level are excluded. How they differ (all years):

| triage level field | visits | mean_age | ambulance_% | admitted_% | critical_% |
|---|---|---|---|---|---|
| blank (-9) | 4780 | 39.200 | 15.400 | 14.600 | 4.200 |
| hospital does not triage (7) | 6461 | 40.000 | 13.300 | 11.500 | 1.500 |
| no triage (0) | 3796 | 38.400 | 13.100 | 9.100 | 2.100 |
| triage level recorded | 99241 | 38.900 | 17.000 | 12.500 | 2.800 |
| unknown (-8) | 29823 | 38.300 | 16.400 | 13.500 | 2.900 |

## 2 Performance on the 2022 test set

Agreement with the triage nurse. Under-triage = model less urgent than the nurse.

| model and decision | macro_f1 | weighted_kappa | undertriage | overtriage | recall_L1 | high_acuity_sensitivity |
|---|---|---|---|---|---|---|
| Logistic Regression, most likely level | 0.365 (0.341 to 0.392) | 0.452 (0.428 to 0.476) | 0.230 (0.211 to 0.250) | 0.162 (0.146 to 0.180) | 0.086 (0.037 to 0.150) | 0.247 (0.223 to 0.274) |
| Random Forest, most likely level | 0.298 (0.280 to 0.321) | 0.368 (0.344 to 0.395) | 0.246 (0.226 to 0.268) | 0.164 (0.148 to 0.182) | 0.050 (0.015 to 0.104) | 0.097 (0.082 to 0.115) |
| XGBoost, most likely level | 0.378 (0.354 to 0.405) | 0.463 (0.436 to 0.488) | 0.231 (0.212 to 0.251) | 0.161 (0.145 to 0.179) | 0.101 (0.042 to 0.174) | 0.268 (0.243 to 0.295) |
| Neural Network (MLP), most likely level | 0.380 (0.356 to 0.405) | 0.466 (0.439 to 0.492) | 0.224 (0.206 to 0.244) | 0.167 (0.152 to 0.184) | 0.094 (0.041 to 0.163) | 0.288 (0.263 to 0.314) |
| XGBoost, cost-sensitive (under-triage x2) | 0.357 (0.336 to 0.381) | 0.410 (0.384 to 0.434) | 0.130 (0.116 to 0.145) | 0.281 (0.259 to 0.303) | 0.122 (0.065 to 0.196) | 0.451 (0.419 to 0.480) |

Effect of the cost-sensitive rule on the same visits (weight 2, chosen on development data as the lowest under-triage with over-triage within 35%):

| metric | change with the cost-sensitive rule |
|---|---|
| macro_f1 | -0.021 (-0.036 to -0.008) |
| weighted_kappa | -0.053 (-0.068 to -0.037) |
| undertriage | -0.101 (-0.109 to -0.093) |
| overtriage | +0.119 (+0.111 to +0.128) |
| recall_L1 | +0.022 (+0.000 to +0.049) |
| high_acuity_sensitivity | +0.183 (+0.163 to +0.203) |

How well the model's probabilities rank the nurse's high-acuity patients, whatever level it then assigns:

| task | patients | AUC | average precision |
|---|---|---|---|
| Level 1 vs the rest | 139 | 0.797 (0.738 to 0.859) | 0.215 (0.138 to 0.314) |
| Level 1-2 vs the rest | 1734 | 0.819 (0.801 to 0.835) | 0.517 (0.472 to 0.559) |

Survey-weighted (PATWT) national estimates:

| decision | macro_f1 | weighted_kappa | undertriage | overtriage | recall_L1 | high_acuity_sensitivity |
|---|---|---|---|---|---|---|
| most likely level | 0.384 | 0.490 | 0.219 | 0.160 | 0.082 | 0.263 |
| cost-sensitive (under-triage x2) | 0.353 | 0.419 | 0.125 | 0.286 | 0.101 | 0.450 |

## 3 Calibration

| data | log_loss | rps | ece |
|---|---|---|---|
| development (out-of-fold) | 0.977 | 0.081 | 0.012 |
| test 2022 | 0.929 | 0.076 | 0.008 |

| level | mean predicted probability | observed frequency |
|---|---|---|
| 1 Immediate | 0.012 | 0.014 |
| 2 Emergent | 0.145 | 0.156 |
| 3 Urgent | 0.503 | 0.523 |
| 4 Semi-urgent | 0.295 | 0.277 |
| 5 Non-urgent | 0.046 | 0.030 |

## 4 Outcomes

Critical = critical care unit, operating room, cath lab, or death. Admitted = admission, observation unit or transfer. Outcome models are trained on all 128,076 development visits, with or without a triage level, and tested on 2022.

| outcome | visits | events | score | AUC | average precision | AUC difference vs nurse |
|---|---|---|---|---|---|---|
| critical | 2022 with a triage level | 415 | nurse triage level | 0.763 (0.738 to 0.791) | 0.130 (0.104 to 0.157) | - |
| critical | 2022 with a triage level | 415 | triage model, predicted level (5 values) | 0.702 (0.680 to 0.725) | 0.123 (0.095 to 0.153) | -0.061 (-0.088 to -0.035) |
| critical | 2022 with a triage level | 415 | triage model, expected level (continuous) | 0.797 (0.774 to 0.818) | 0.215 (0.175 to 0.260) | +0.034 (+0.005 to +0.060) |
| critical | 2022 with a triage level | 415 | outcome model without medical history | 0.826 (0.803 to 0.852) | 0.237 (0.188 to 0.294) | +0.064 (+0.038 to +0.091) |
| critical | 2022 with a triage level | 415 | outcome model trained only on visits with a triage level | 0.835 (0.812 to 0.859) | 0.241 (0.192 to 0.296) | +0.072 (+0.045 to +0.100) |
| critical | 2022 with a triage level | 415 | outcome model | 0.838 (0.816 to 0.862) | 0.250 (0.199 to 0.303) | +0.076 (+0.049 to +0.103) |
| critical | 2022 with a triage level | 415 | outcome model + nurse level | 0.858 (0.838 to 0.880) | 0.271 (0.222 to 0.324) | +0.095 (+0.074 to +0.115) |
| critical | all 2022 visits | 600 | outcome model | 0.849 (0.830 to 0.868) | 0.268 (0.226 to 0.313) | - |
| admitted | 2022 with a triage level | 1510 | nurse triage level | 0.730 (0.715 to 0.745) | 0.277 (0.244 to 0.308) | - |
| admitted | 2022 with a triage level | 1510 | triage model, predicted level (5 values) | 0.683 (0.671 to 0.693) | 0.258 (0.230 to 0.286) | -0.047 (-0.062 to -0.031) |
| admitted | 2022 with a triage level | 1510 | triage model, expected level (continuous) | 0.791 (0.778 to 0.804) | 0.387 (0.348 to 0.427) | +0.062 (+0.045 to +0.079) |
| admitted | 2022 with a triage level | 1510 | outcome model without medical history | 0.825 (0.813 to 0.838) | 0.485 (0.446 to 0.525) | +0.096 (+0.079 to +0.112) |
| admitted | 2022 with a triage level | 1510 | outcome model trained only on visits with a triage level | 0.841 (0.829 to 0.854) | 0.520 (0.476 to 0.561) | +0.112 (+0.095 to +0.129) |
| admitted | 2022 with a triage level | 1510 | outcome model | 0.841 (0.829 to 0.854) | 0.520 (0.477 to 0.561) | +0.111 (+0.096 to +0.127) |
| admitted | 2022 with a triage level | 1510 | outcome model + nurse level | 0.856 (0.844 to 0.868) | 0.540 (0.497 to 0.582) | +0.126 (+0.113 to +0.141) |
| admitted | all 2022 visits | 2320 | outcome model | 0.834 (0.822 to 0.846) | 0.510 (0.473 to 0.544) | - |

Calibration of the outcome models on all 2022 visits (slope 1 and intercept 0 are perfect):

| outcome | visits | observed rate | mean predicted risk | observed/expected | calibration slope | calibration intercept | Brier score |
|---|---|---|---|---|---|---|---|
| critical | 16025 | 0.037 | 0.031 | 1.223 | 0.893 | -0.042 | 0.032 |
| admitted | 16025 | 0.145 | 0.138 | 1.052 | 0.929 | -0.019 | 0.094 |

Decision curve, critical outcome: net benefit per 1,000 patients of each way of deciding whom to act on:

| act when risk is at least | flag everyone | nurse Level 1-2 | nurse Level 1-3 | outcome model | outcome model + nurse level |
|---|---|---|---|---|---|
| 2% | 21.080 | 19.526 | 25.845 | 27.700 | 28.136 |
| 5% | -9.833 | 14.778 | 4.775 | 16.449 | 17.929 |
| 10% | -65.935 | 6.161 | -33.463 | 10.200 | 11.169 |
| 20% | -199.177 | -14.304 | -124.277 | 4.286 | 5.633 |

Second-look alert. Of the 415 patients with a critical outcome in 2022, 185 were given Level 3-5 by the nurse. The alert flags Level 3-5 patients whose risk (outcome model + nurse level) passes a cut-off fixed on development data:

| planned alert rate | risk cut-off | alerts per 100 Level 3-5 patients | critical patients caught | alerts that are critical | alerts per critical patient found |
|---|---|---|---|---|---|
| 5% | 5.6% | 5.8 (5.0 to 6.5) | 0.324 (0.248 to 0.406) | 0.123 (0.081 to 0.170) | 8.133 |
| 10% | 3.5% | 11.7 (10.5 to 12.9) | 0.503 (0.413 to 0.592) | 0.093 (0.064 to 0.124) | 10.699 |
| 20% | 1.9% | 23.6 (21.9 to 25.4) | 0.746 (0.672 to 0.817) | 0.069 (0.050 to 0.089) | 14.493 |

The 10% alert by age group (one cut-off for everyone):

| age | Level 3-5 patients | critical among them | alerts per 100 patients | critical patients caught | alerts that are critical |
|---|---|---|---|---|---|
| under 18 | 1834 | 14 | 2.617 | 0.286 | 0.083 |
| 18-64 | 5091 | 92 | 8.800 | 0.457 | 0.094 |
| 65 and over | 1548 | 79 | 32.235 | 0.595 | 0.094 |

Age-specific cut-offs compared with one cut-off:

| alert policy | alerts per 100 patients | critical patients caught | alerts that are critical | caught, 65 and over | alerts per 100, 65 and over | change in caught vs one cut-off |
|---|---|---|---|---|---|---|
| one cut-off for everyone (used) | 11.743 | 0.503 | 0.093 | 0.595 | 32.235 | - |
| same alert rate in every age group | 11.708 | 0.400 | 0.075 | 0.241 | 10.401 | -0.103 (-0.171 to -0.026) |
| one cut-off, 65 and over capped at 20 alerts per 100 | 9.513 | 0.443 | 0.102 | 0.456 | 20.026 | -0.059 (-0.092 to -0.032) |
| one cut-off for everyone, raised to the capped policy's 806 alerts | 9.513 | 0.443 | 0.102 | 0.544 | 27.196 | -0.059 (-0.097 to -0.028) |

Outcome-based under-triage (share of patients with the outcome who were given Level 3-5):

| outcome | patients | triaged by | given Level 3-5 |
|---|---|---|---|
| critical | 415 | nurse | 0.446 (0.382 to 0.511) |
| critical | 415 | model, most likely level | 0.716 (0.662 to 0.775) |
| critical | 415 | model, cost-sensitive (under-triage x2) | 0.542 (0.491 to 0.596) |
| admitted | 1510 | nurse | 0.574 (0.533 to 0.613) |
| admitted | 1510 | model, most likely level | 0.790 (0.768 to 0.811) |
| admitted | 1510 | model, cost-sensitive (under-triage x2) | 0.623 (0.600 to 0.648) |

Patients the nurse placed at Level 3 in 2022, split by the admission model's risk:

| admission risk (model) | visits | admitted_pct | critical_pct |
|---|---|---|---|
| lowest third | 1780 | 3.500 | 0.700 |
| middle third | 1780 | 9.800 | 1.900 |
| highest third | 1780 | 31.000 | 7.000 |

## 5 Fairness (2022 test set)

Triage columns use the cost-sensitive (under-triage x2) level; admission columns use the outcome model. Race/ethnicity and payer are not model inputs.

| group | visits | mean nurse level | mean model level | undertriage | overtriage | high_acuity_sensitivity | critical outcomes | critical AUC | critical observed/expected | admission AUC | admission observed/expected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 10207 | 3.154 | 2.989 | 0.130 | 0.281 | 0.451 | 415 | 0.838 | 1.300 | 0.841 | 1.047 |
| age under 18 | 2046 | 3.419 | 3.259 | 0.154 | 0.304 | 0.325 | 29 | 0.853 | 1.352 | 0.808 | 1.240 |
| age 18-64 | 6070 | 3.156 | 2.973 | 0.119 | 0.287 | 0.428 | 202 | 0.835 | 1.390 | 0.825 | 1.078 |
| age 65+ | 2091 | 2.886 | 2.770 | 0.138 | 0.239 | 0.541 | 184 | 0.749 | 1.207 | 0.790 | 0.982 |
| female | 5356 | 3.157 | 2.995 | 0.120 | 0.272 | 0.418 | 193 | 0.856 | 1.281 | 0.843 | 1.031 |
| male | 4851 | 3.150 | 2.981 | 0.141 | 0.290 | 0.481 | 222 | 0.820 | 1.317 | 0.837 | 1.062 |
| non-Hispanic White | 5599 | 3.129 | 2.967 | 0.126 | 0.273 | 0.465 | 272 | 0.818 | 1.425 | 0.836 | 1.049 |
| non-Hispanic Black | 2438 | 3.180 | 2.996 | 0.135 | 0.299 | 0.467 | 72 | 0.877 | 1.004 | 0.839 | 0.946 |
| Hispanic | 1741 | 3.210 | 3.053 | 0.134 | 0.284 | 0.349 | 43 | 0.854 | 1.122 | 0.852 | 1.123 |
| non-Hispanic other | 429 | 3.096 | 2.963 | 0.135 | 0.261 | 0.494 | 28 | 0.849 | 1.530 | 0.861 | 1.302 |
| payer: private | 2519 | 3.143 | 3.021 | 0.135 | 0.248 | 0.404 | 103 | 0.828 | 1.761 | 0.821 | 1.186 |
| payer: Medicare | 2154 | 2.901 | 2.781 | 0.139 | 0.246 | 0.540 | 170 | 0.783 | 1.182 | 0.794 | 0.989 |
| payer: Medicaid/CHIP | 3950 | 3.262 | 3.061 | 0.126 | 0.309 | 0.420 | 94 | 0.849 | 1.172 | 0.836 | 1.046 |
| payer: self-pay | 519 | 3.287 | 3.073 | 0.123 | 0.322 | 0.360 | 10 | 0.874 | 1.054 | 0.823 | 0.941 |

## 6 Robustness

Feature-group ablation (development set, hospitals held out):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| all features | 0.977 | 0.081 | 0.012 | 0.372 | 0.450 | 0.422 |
| without vital signs and pain | 0.990 | 0.082 | 0.009 | 0.352 | 0.434 | 0.396 |
| without age-adjusted danger flags | 0.978 | 0.081 | 0.011 | 0.370 | 0.450 | 0.421 |
| without reason for visit | 1.104 | 0.094 | 0.025 | 0.281 | 0.267 | 0.270 |
| without medical history | 0.980 | 0.081 | 0.010 | 0.370 | 0.447 | 0.418 |
| without arrival mode | 0.985 | 0.082 | 0.012 | 0.368 | 0.437 | 0.406 |
| without age | 0.982 | 0.081 | 0.011 | 0.370 | 0.447 | 0.412 |

Random folds vs hospital folds (development set):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| hospitals held out (used) | 0.977 | 0.081 | 0.012 | 0.372 | 0.450 | 0.422 |
| random folds (hospitals shared) | 0.966 | 0.080 | 0.010 | 0.381 | 0.459 | 0.429 |

Effect of pooling more years (tested on 2022):

| training years | training visits | Level 1 training visits | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity |
|---|---|---|---|---|---|---|---|---|
| 2021 | 10495 | 229 | 1.010 | 0.082 | 0.073 | 0.314 | 0.354 | 0.423 |
| 2019-2021 | 33714 | 527 | 0.941 | 0.077 | 0.028 | 0.338 | 0.394 | 0.464 |
| 2017-2021 | 60127 | 852 | 0.932 | 0.076 | 0.014 | 0.351 | 0.401 | 0.464 |
| 2015-2021 | 89034 | 1166 | 0.929 | 0.076 | 0.008 | 0.357 | 0.410 | 0.451 |

Temporal validation (trained on every year before the test year):

| test year | training visits | log_loss | weighted_kappa | high_acuity_sensitivity (cost rule) | critical AUC | critical observed/expected | admitted AUC | admitted observed/expected |
|---|---|---|---|---|---|---|---|---|
| 2018 | 41117 | 1.012 | 0.424 | 0.348 | 0.847 | 1.114 | 0.836 | 1.165 |
| 2019 | 55320 | 0.957 | 0.456 | 0.390 | 0.852 | 1.014 | 0.845 | 1.036 |
| 2020 | 68915 | 0.941 | 0.460 | 0.447 | 0.867 | 1.348 | 0.843 | 1.064 |
| 2021 | 78539 | 0.975 | 0.442 | 0.427 | 0.849 | 1.049 | 0.847 | 1.046 |
| 2022 | 89034 | 0.929 | 0.463 | 0.451 | 0.849 | 1.223 | 0.834 | 1.052 |

Share of total attribution by input, mean absolute SHAP value on 3,000 visits from 2022 (top 15 for critical outcome):

| feature | triage level | critical outcome | hospital admission |
|---|---|---|---|
| RFV1_3D | 26.500 | 17.500 | 20.400 |
| AGE | 6.000 | 11.100 | 10.400 |
| ARREMS | 7.100 | 10.600 | 7.900 |
| N_CONDITIONS | 5.400 | 7.400 | 11.800 |
| RFV2_3D | 7.800 | 5.500 | 5.800 |
| SHOCK_INDEX | 2.200 | 3.500 | 2.100 |
| N_DANGER | 2.300 | 2.900 | 3.300 |
| TEMPF | 3.400 | 2.900 | 2.700 |
| PAINSCALE | 3.800 | 2.600 | 3.000 |
| RESPR | 2.200 | 2.500 | 2.000 |
| RFV1_MODULE | 3.300 | 2.200 | 2.600 |
| SEX | 1.400 | 2.100 | 1.900 |
| BPDIAS | 1.900 | 2.100 | 1.800 |
| PULSE | 2.500 | 2.000 | 2.500 |
| AMBTRANSFER | 1.400 | 1.700 | 1.300 |

Class-conditional conformal sets, thresholds from development out-of-fold probabilities, tested on 2022:

| target coverage | coverage_% | L1 coverage_% | L2 coverage_% | L3 coverage_% | L4 coverage_% | L5 coverage_% | mean set size | single-level sets_% |
|---|---|---|---|---|---|---|---|---|
| 90% | 91.160 | 97.120 | 92.290 | 90.900 | 90.620 | 92.180 | 3.570 | 2.110 |
| 80% | 81.480 | 93.530 | 82.950 | 80.990 | 80.890 | 82.410 | 2.730 | 9.350 |
