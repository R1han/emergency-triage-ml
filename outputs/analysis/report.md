# Analysis report

Selected model: **XGBoost** {"max_depth": 4, "learning_rate": 0.1}. Development set 2015-2021 (89,034 visits), test set 2022 (10,207 visits, 147 hospitals). All confidence intervals resample whole hospitals (1,000 replicates).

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
| Logistic Regression, most likely level | 0.375 (0.350 to 0.403) | 0.462 (0.436 to 0.488) | 0.229 (0.209 to 0.248) | 0.161 (0.145 to 0.178) | 0.101 (0.042 to 0.174) | 0.257 (0.231 to 0.286) |
| Random Forest, most likely level | 0.341 (0.320 to 0.366) | 0.424 (0.396 to 0.450) | 0.239 (0.219 to 0.260) | 0.156 (0.140 to 0.173) | 0.058 (0.019 to 0.115) | 0.175 (0.154 to 0.197) |
| XGBoost, most likely level | 0.383 (0.359 to 0.410) | 0.460 (0.433 to 0.487) | 0.229 (0.210 to 0.250) | 0.160 (0.144 to 0.178) | 0.122 (0.062 to 0.205) | 0.265 (0.239 to 0.292) |
| Neural Network (MLP), most likely level | 0.379 (0.355 to 0.407) | 0.460 (0.434 to 0.488) | 0.229 (0.209 to 0.248) | 0.163 (0.146 to 0.179) | 0.086 (0.035 to 0.158) | 0.261 (0.234 to 0.290) |
| Stacking (all four models), most likely level | 0.394 (0.368 to 0.422) | 0.478 (0.450 to 0.506) | 0.230 (0.210 to 0.250) | 0.154 (0.138 to 0.170) | 0.115 (0.057 to 0.194) | 0.277 (0.251 to 0.305) |
| XGBoost, cost-sensitive (under-triage x2) | 0.357 (0.334 to 0.382) | 0.414 (0.388 to 0.439) | 0.132 (0.117 to 0.149) | 0.279 (0.257 to 0.302) | 0.129 (0.068 to 0.208) | 0.444 (0.413 to 0.475) |

Effect of the cost-sensitive rule on the same visits (weight 2, chosen on development data as the lowest under-triage with over-triage within 35%):

| metric | change with the cost-sensitive rule |
|---|---|
| macro_f1 | -0.026 (-0.039 to -0.014) |
| weighted_kappa | -0.046 (-0.062 to -0.031) |
| undertriage | -0.097 (-0.105 to -0.089) |
| overtriage | +0.119 (+0.109 to +0.129) |
| recall_L1 | +0.007 (+0.000 to +0.023) |
| high_acuity_sensitivity | +0.179 (+0.161 to +0.198) |

How well the model's probabilities rank the nurse's high-acuity patients, whatever level it then assigns:

| task | patients | AUC | average precision |
|---|---|---|---|
| Level 1 vs the rest | 139 | 0.816 (0.766 to 0.871) | 0.230 (0.146 to 0.336) |
| Level 1-2 vs the rest | 1734 | 0.821 (0.803 to 0.838) | 0.519 (0.475 to 0.561) |

Survey-weighted (PATWT) national estimates:

| decision | macro_f1 | weighted_kappa | undertriage | overtriage | recall_L1 | high_acuity_sensitivity |
|---|---|---|---|---|---|---|
| most likely level | 0.385 | 0.486 | 0.218 | 0.158 | 0.095 | 0.248 |
| cost-sensitive (under-triage x2) | 0.353 | 0.427 | 0.128 | 0.284 | 0.100 | 0.449 |

## 3 Calibration

| data | log_loss | rps | ece |
|---|---|---|---|
| development (out-of-fold) | 0.971 | 0.080 | 0.009 |
| test 2022 | 0.924 | 0.076 | 0.014 |

| level | mean predicted probability | observed frequency |
|---|---|---|
| 1 Immediate | 0.014 | 0.014 |
| 2 Emergent | 0.145 | 0.156 |
| 3 Urgent | 0.501 | 0.523 |
| 4 Semi-urgent | 0.294 | 0.277 |
| 5 Non-urgent | 0.046 | 0.030 |

## 4 Outcomes

Critical = critical care unit, operating room, cath lab, or death. Admitted = admission, observation unit or transfer. Outcome models are trained on all 128,076 development visits, with or without a triage level, and tested on 2022.

| outcome | visits | events | score | AUC | average precision | AUC difference vs nurse |
|---|---|---|---|---|---|---|
| critical | 2022 with a triage level | 415 | nurse triage level | 0.763 (0.738 to 0.791) | 0.130 (0.104 to 0.157) | - |
| critical | 2022 with a triage level | 415 | triage model, predicted level (5 values) | 0.699 (0.678 to 0.721) | 0.125 (0.097 to 0.157) | -0.064 (-0.087 to -0.042) |
| critical | 2022 with a triage level | 415 | triage model, expected level (continuous) | 0.798 (0.777 to 0.820) | 0.222 (0.182 to 0.267) | +0.036 (+0.008 to +0.062) |
| critical | 2022 with a triage level | 415 | outcome model without medical history | 0.830 (0.806 to 0.854) | 0.247 (0.196 to 0.302) | +0.067 (+0.041 to +0.093) |
| critical | 2022 with a triage level | 415 | outcome model trained only on visits with a triage level | 0.844 (0.823 to 0.867) | 0.261 (0.206 to 0.320) | +0.081 (+0.055 to +0.109) |
| critical | 2022 with a triage level | 415 | outcome model | 0.846 (0.826 to 0.869) | 0.270 (0.218 to 0.324) | +0.084 (+0.057 to +0.110) |
| critical | 2022 with a triage level | 415 | outcome model + nurse level | 0.865 (0.844 to 0.886) | 0.295 (0.244 to 0.351) | +0.102 (+0.082 to +0.122) |
| critical | all 2022 visits | 600 | outcome model | 0.855 (0.836 to 0.872) | 0.280 (0.236 to 0.325) | - |
| admitted | 2022 with a triage level | 1510 | nurse triage level | 0.730 (0.715 to 0.745) | 0.277 (0.244 to 0.308) | - |
| admitted | 2022 with a triage level | 1510 | triage model, predicted level (5 values) | 0.681 (0.669 to 0.693) | 0.255 (0.227 to 0.283) | -0.048 (-0.064 to -0.031) |
| admitted | 2022 with a triage level | 1510 | triage model, expected level (continuous) | 0.790 (0.777 to 0.804) | 0.390 (0.353 to 0.430) | +0.061 (+0.044 to +0.079) |
| admitted | 2022 with a triage level | 1510 | outcome model without medical history | 0.833 (0.821 to 0.846) | 0.498 (0.456 to 0.537) | +0.103 (+0.088 to +0.121) |
| admitted | 2022 with a triage level | 1510 | outcome model trained only on visits with a triage level | 0.844 (0.832 to 0.857) | 0.531 (0.487 to 0.572) | +0.114 (+0.099 to +0.130) |
| admitted | 2022 with a triage level | 1510 | outcome model | 0.845 (0.833 to 0.858) | 0.528 (0.485 to 0.567) | +0.115 (+0.100 to +0.132) |
| admitted | 2022 with a triage level | 1510 | outcome model + nurse level | 0.857 (0.845 to 0.868) | 0.545 (0.502 to 0.585) | +0.127 (+0.114 to +0.141) |
| admitted | all 2022 visits | 2320 | outcome model | 0.839 (0.827 to 0.849) | 0.517 (0.479 to 0.551) | - |

Calibration of the outcome models on all 2022 visits (slope 1 and intercept 0 are perfect). The risks are recalibrated on the two most recent development years:

| outcome | visits | observed rate | mean predicted risk | observed/expected | observed/expected before recalibration | calibration slope | calibration intercept | Brier score |
|---|---|---|---|---|---|---|---|---|
| critical | 16025 | 0.037 | 0.035 | 1.057 | 1.231 | 0.975 | 0.003 | 0.031 |
| admitted | 16025 | 0.145 | 0.144 | 1.005 | 1.058 | 0.975 | -0.026 | 0.093 |

Decision curve, critical outcome: net benefit per 1,000 patients of each way of deciding whom to act on:

| act when risk is at least | flag everyone | nurse Level 1-2 | nurse Level 1-3 | outcome model | outcome model + nurse level |
|---|---|---|---|---|---|
| 2% | 21.080 | 19.526 | 25.845 | 29.422 | 29.324 |
| 5% | -9.833 | 14.778 | 4.775 | 17.949 | 19.754 |
| 10% | -65.935 | 6.161 | -33.463 | 10.799 | 11.365 |
| 20% | -199.177 | -14.304 | -124.277 | 4.801 | 6.589 |

Second-look alert. Of the 415 patients with a critical outcome in 2022, 185 were given Level 3-5 by the nurse. The alert flags Level 3-5 patients whose risk (outcome model + nurse level) passes a cut-off fixed on development data:

| planned alert rate | risk cut-off | alerts per 100 Level 3-5 patients | critical patients caught | alerts that are critical | alerts per critical patient found |
|---|---|---|---|---|---|
| 5% | 6.1% | 6.0 (5.1 to 6.8) | 0.335 (0.244 to 0.431) | 0.122 (0.078 to 0.171) | 8.177 |
| 10% | 4.0% | 12.1 (10.9 to 13.2) | 0.524 (0.436 to 0.611) | 0.095 (0.066 to 0.127) | 10.567 |
| 20% | 2.3% | 24.0 (22.1 to 25.9) | 0.746 (0.661 to 0.819) | 0.068 (0.049 to 0.089) | 14.754 |

The 10% alert by age group (one cut-off for everyone):

| age | Level 3-5 patients | critical among them | alerts per 100 patients | critical patients caught | alerts that are critical |
|---|---|---|---|---|---|
| under 18 | 1834 | 14 | 2.181 | 0.286 | 0.100 |
| 18-64 | 5091 | 92 | 8.348 | 0.413 | 0.089 |
| 65 and over | 1548 | 79 | 36.176 | 0.696 | 0.098 |

Age-specific cut-offs compared with one cut-off:

| alert policy | alerts per 100 patients | critical patients caught | alerts that are critical | caught, 65 and over | alerts per 100, 65 and over | change in caught vs one cut-off |
|---|---|---|---|---|---|---|
| one cut-off for everyone (used) | 12.097 | 0.524 | 0.095 | 0.696 | 36.176 | - |
| same alert rate in every age group | 11.602 | 0.422 | 0.079 | 0.253 | 9.948 | -0.103 (-0.179 to -0.030) |
| one cut-off, 65 and over capped at 20 alerts per 100 | 9.371 | 0.438 | 0.102 | 0.494 | 21.253 | -0.086 (-0.132 to -0.048) |
| one cut-off for everyone, raised to the capped policy's 794 alerts | 9.371 | 0.449 | 0.105 | 0.608 | 29.070 | -0.076 (-0.114 to -0.042) |

Outcome-based under-triage (share of patients with the outcome who were given Level 3-5):

| outcome | patients | triaged by | given Level 3-5 |
|---|---|---|---|
| critical | 415 | nurse | 0.446 (0.382 to 0.511) |
| critical | 415 | model, most likely level | 0.716 (0.669 to 0.760) |
| critical | 415 | model, cost-sensitive (under-triage x2) | 0.554 (0.503 to 0.607) |
| admitted | 1510 | nurse | 0.574 (0.533 to 0.613) |
| admitted | 1510 | model, most likely level | 0.789 (0.769 to 0.810) |
| admitted | 1510 | model, cost-sensitive (under-triage x2) | 0.630 (0.605 to 0.656) |

Patients the nurse placed at Level 3 in 2022, split by the admission model's risk:

| admission risk (model) | visits | admitted_pct | critical_pct |
|---|---|---|---|
| lowest third | 1780 | 3.500 | 0.600 |
| middle third | 1780 | 9.500 | 1.800 |
| highest third | 1780 | 31.300 | 7.200 |

## 5 Fairness (2022 test set)

Triage columns use the cost-sensitive (under-triage x2) level; admission columns use the outcome model. Race/ethnicity and payer are not model inputs.

| group | visits | mean nurse level | mean model level | undertriage | overtriage | high_acuity_sensitivity | critical outcomes | critical AUC | critical observed/expected | admission AUC | admission observed/expected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 10207 | 3.154 | 2.990 | 0.132 | 0.279 | 0.444 | 415 | 0.846 | 1.124 | 0.845 | 1.001 |
| age under 18 | 2046 | 3.419 | 3.268 | 0.156 | 0.296 | 0.311 | 29 | 0.855 | 1.092 | 0.828 | 1.114 |
| age 18-64 | 6070 | 3.156 | 2.974 | 0.123 | 0.288 | 0.418 | 202 | 0.843 | 1.189 | 0.828 | 1.013 |
| age 65+ | 2091 | 2.886 | 2.766 | 0.136 | 0.239 | 0.543 | 184 | 0.768 | 1.066 | 0.796 | 0.968 |
| female | 5356 | 3.157 | 2.996 | 0.124 | 0.273 | 0.417 | 193 | 0.865 | 1.092 | 0.847 | 0.986 |
| male | 4851 | 3.150 | 2.984 | 0.141 | 0.287 | 0.469 | 222 | 0.826 | 1.154 | 0.842 | 1.016 |
| non-Hispanic White | 5599 | 3.129 | 2.974 | 0.130 | 0.270 | 0.451 | 272 | 0.826 | 1.231 | 0.840 | 1.009 |
| non-Hispanic Black | 2438 | 3.180 | 2.987 | 0.134 | 0.306 | 0.467 | 72 | 0.887 | 0.879 | 0.848 | 0.908 |
| Hispanic | 1741 | 3.210 | 3.056 | 0.138 | 0.282 | 0.344 | 43 | 0.866 | 0.935 | 0.849 | 1.044 |
| non-Hispanic other | 429 | 3.096 | 2.963 | 0.128 | 0.245 | 0.529 | 28 | 0.843 | 1.383 | 0.861 | 1.229 |
| payer: private | 2519 | 3.143 | 3.037 | 0.142 | 0.238 | 0.368 | 103 | 0.831 | 1.524 | 0.827 | 1.115 |
| payer: Medicare | 2154 | 2.901 | 2.773 | 0.137 | 0.247 | 0.540 | 170 | 0.792 | 1.030 | 0.796 | 0.969 |
| payer: Medicaid/CHIP | 3950 | 3.262 | 3.063 | 0.127 | 0.309 | 0.428 | 94 | 0.858 | 0.996 | 0.841 | 0.984 |
| payer: self-pay | 519 | 3.287 | 3.079 | 0.131 | 0.322 | 0.307 | 10 | 0.900 | 0.922 | 0.818 | 0.882 |

## 6 Robustness

Feature-group ablation (development set, hospitals held out):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| all features | 0.971 | 0.080 | 0.009 | 0.377 | 0.455 | 0.426 |
| without vital signs and pain | 0.983 | 0.082 | 0.009 | 0.355 | 0.436 | 0.399 |
| without age-adjusted danger flags | 0.971 | 0.080 | 0.011 | 0.375 | 0.455 | 0.423 |
| without reason for visit | 1.093 | 0.093 | 0.009 | 0.277 | 0.261 | 0.265 |
| without words of the reason names | 0.978 | 0.081 | 0.013 | 0.368 | 0.442 | 0.409 |
| without medical history | 0.974 | 0.081 | 0.010 | 0.375 | 0.451 | 0.425 |
| without arrival mode | 0.978 | 0.081 | 0.011 | 0.371 | 0.443 | 0.411 |
| without age | 0.976 | 0.081 | 0.009 | 0.375 | 0.452 | 0.418 |

Random folds vs hospital folds (development set):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| hospitals held out (used) | 0.971 | 0.080 | 0.009 | 0.377 | 0.455 | 0.426 |
| random folds (hospitals shared) | 0.962 | 0.080 | 0.010 | 0.385 | 0.461 | 0.428 |

Effect of pooling more years (tested on 2022):

| training years | training visits | Level 1 training visits | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity |
|---|---|---|---|---|---|---|---|---|
| 2021 | 10495 | 229 | 0.957 | 0.078 | 0.034 | 0.339 | 0.385 | 0.477 |
| 2019-2021 | 33714 | 527 | 0.925 | 0.076 | 0.014 | 0.347 | 0.396 | 0.465 |
| 2017-2021 | 60127 | 852 | 0.923 | 0.075 | 0.007 | 0.353 | 0.405 | 0.461 |
| 2015-2021 | 89034 | 1166 | 0.924 | 0.076 | 0.014 | 0.357 | 0.414 | 0.444 |

Temporal validation (trained on every year before the test year; risks as trained, before recalibration):

| test year | training visits | log_loss | weighted_kappa | high_acuity_sensitivity (cost rule) | critical AUC | critical observed/expected | admitted AUC | admitted observed/expected |
|---|---|---|---|---|---|---|---|---|
| 2018 | 41117 | 0.998 | 0.427 | 0.368 | 0.852 | 1.108 | 0.841 | 1.174 |
| 2019 | 55320 | 0.947 | 0.465 | 0.407 | 0.855 | 1.008 | 0.850 | 1.040 |
| 2020 | 68915 | 0.936 | 0.471 | 0.452 | 0.870 | 1.341 | 0.847 | 1.062 |
| 2021 | 78539 | 0.970 | 0.445 | 0.427 | 0.851 | 1.061 | 0.850 | 1.047 |
| 2022 | 89034 | 0.924 | 0.460 | 0.444 | 0.855 | 1.231 | 0.839 | 1.058 |

Geographic validation (one US region held out of training entirely, tested on that region in 2022):

| held-out region | 2022 visits | weighted_kappa | critical events | critical AUC | critical AUC, model trained on all regions | critical observed/expected | admitted events | admitted AUC | admitted AUC, model trained on all regions | admitted observed/expected |
|---|---|---|---|---|---|---|---|---|---|---|
| Northeast | 3459 | 0.487 | 96 | 0.796 | 0.813 | 0.916 | 530 | 0.819 | 0.822 | 1.194 |
| Midwest | 4512 | 0.443 | 245 | 0.852 | 0.852 | 1.775 | 771 | 0.841 | 0.844 | 1.191 |
| South | 4124 | 0.443 | 159 | 0.883 | 0.887 | 1.209 | 523 | 0.837 | 0.841 | 0.885 |
| West | 3930 | 0.461 | 100 | 0.835 | 0.844 | 0.929 | 496 | 0.841 | 0.845 | 0.991 |

National estimates for 2022 (survey weights; intervals resample sampling units within strata):

| measure | sample estimate | national estimate (95% CI) |
|---|---|---|
| Critical-outcome AUC, outcome model (all visits) | 0.855 | 0.862 (0.844 to 0.880) |
| Admission AUC, outcome model (all visits) | 0.839 | 0.843 (0.827 to 0.859) |
| Critical-outcome AUC, nurse triage level | 0.763 | 0.762 (0.733 to 0.792) |
| Critical-outcome AUC, outcome model + nurse level | 0.865 | 0.875 (0.854 to 0.895) |
| Weighted kappa, most likely level | 0.460 | 0.486 (0.456 to 0.514) |
| Under-triage, cost-sensitive level | 0.132 | 0.128 (0.113 to 0.145) |
| Critical outcome, share of all visits | 0.037 | 0.036 (0.028 to 0.045) |

Share of total attribution by input, mean absolute SHAP value on 3,000 visits from 2022 (top 15 for critical outcome):

| feature | triage level | critical outcome | hospital admission |
|---|---|---|---|
| REASON_WORDS | 31.000 | 20.000 | 24.900 |
| ARREMS | 6.500 | 12.300 | 7.200 |
| AGE | 5.600 | 11.700 | 10.000 |
| N_CONDITIONS | 5.600 | 7.400 | 9.900 |
| RFV1_3D | 10.600 | 6.000 | 7.800 |
| SHOCK_INDEX | 1.600 | 3.200 | 2.200 |
| N_DANGER | 2.400 | 3.200 | 3.100 |
| TEMPF | 2.800 | 2.700 | 2.400 |
| SEX | 1.100 | 2.200 | 1.700 |
| PAINSCALE | 3.200 | 2.100 | 2.600 |
| RESPR | 1.800 | 1.900 | 1.800 |
| PULSE | 2.200 | 1.900 | 2.100 |
| RFV1_MODULE | 2.100 | 1.900 | 1.500 |
| AMBTRANSFER | 1.400 | 1.900 | 1.100 |
| CAD | 0.100 | 1.700 | 0.800 |

Class-conditional conformal sets, thresholds from development out-of-fold probabilities, tested on 2022:

| target coverage | coverage_% | L1 coverage_% | L2 coverage_% | L3 coverage_% | L4 coverage_% | L5 coverage_% | mean set size | single-level sets_% |
|---|---|---|---|---|---|---|---|---|
| 90% | 91.110 | 98.560 | 92.540 | 90.670 | 90.590 | 92.830 | 3.540 | 2.760 |
| 80% | 81.470 | 94.960 | 83.010 | 81.180 | 80.180 | 84.360 | 2.690 | 11.470 |
