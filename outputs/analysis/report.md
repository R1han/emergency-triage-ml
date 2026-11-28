# Analysis report

Selected model: **XGBoost** {"max_depth": 6, "learning_rate": 0.1}. Development set 2015-2021 (89,034 visits), test set 2022 (10,207 visits, 147 hospitals). All confidence intervals resample whole hospitals (1,000 replicates).

## 1 Cohort

| YEAR | visits | labelled | labelled_% | L1_% | L2_% | L3_% | L4_% | L5_% |
|---|---|---|---|---|---|---|---|---|
| 2015 | 21061 | 15093 | 71.700 | 1.400 | 10.500 | 43.800 | 37.400 | 6.900 |
| 2016 | 19467 | 13814 | 71.000 | 0.800 | 11.100 | 47.200 | 34.700 | 6.200 |
| 2017 | 16709 | 12210 | 73.100 | 1.200 | 12.600 | 47.200 | 33.600 | 5.500 |
| 2018 | 20291 | 14203 | 70.000 | 1.300 | 14.000 | 49.000 | 30.800 | 5.000 |
| 2019 | 19481 | 13595 | 69.800 | 1.500 | 13.800 | 50.600 | 30.000 | 4.100 |
| 2020 | 14860 | 9624 | 64.800 | 1.000 | 15.500 | 51.600 | 27.600 | 4.200 |
| 2021 | 16207 | 10495 | 64.800 | 2.200 | 15.700 | 51.700 | 26.400 | 4.000 |
| 2022 | 16025 | 10207 | 63.700 | 1.400 | 15.600 | 52.300 | 27.700 | 3.000 |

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
| Logistic Regression, most likely level | 0.361 (0.337 to 0.388) | 0.442 (0.417 to 0.466) | 0.234 (0.214 to 0.254) | 0.161 (0.145 to 0.178) | 0.094 (0.041 to 0.163) | 0.224 (0.202 to 0.249) |
| Random Forest, most likely level | 0.309 (0.289 to 0.332) | 0.372 (0.346 to 0.397) | 0.247 (0.228 to 0.268) | 0.164 (0.148 to 0.181) | 0.058 (0.019 to 0.115) | 0.112 (0.097 to 0.130) |
| XGBoost, most likely level | 0.383 (0.358 to 0.409) | 0.455 (0.430 to 0.480) | 0.231 (0.213 to 0.251) | 0.162 (0.146 to 0.180) | 0.122 (0.063 to 0.201) | 0.257 (0.233 to 0.282) |
| Neural Network (MLP), most likely level | 0.388 (0.362 to 0.414) | 0.473 (0.449 to 0.497) | 0.235 (0.218 to 0.254) | 0.156 (0.140 to 0.173) | 0.122 (0.061 to 0.205) | 0.287 (0.263 to 0.314) |
| XGBoost, cost-sensitive (under-triage x2) | 0.358 (0.334 to 0.381) | 0.402 (0.376 to 0.425) | 0.133 (0.119 to 0.149) | 0.281 (0.260 to 0.303) | 0.137 (0.076 to 0.217) | 0.439 (0.408 to 0.470) |

Effect of the cost-sensitive rule on the same visits (weight 2, chosen on development data as the lowest under-triage with over-triage within 35%):

| metric | change with the cost-sensitive rule |
|---|---|
| macro_f1 | -0.025 (-0.038 to -0.010) |
| weighted_kappa | -0.054 (-0.068 to -0.038) |
| undertriage | -0.098 (-0.107 to -0.091) |
| overtriage | +0.119 (+0.109 to +0.128) |
| recall_L1 | +0.014 (+0.000 to +0.036) |
| high_acuity_sensitivity | +0.182 (+0.163 to +0.201) |

Survey-weighted (PATWT) national estimates:

| decision | macro_f1 | weighted_kappa | undertriage | overtriage | recall_L1 | high_acuity_sensitivity |
|---|---|---|---|---|---|---|
| most likely level | 0.384 | 0.483 | 0.221 | 0.162 | 0.083 | 0.249 |
| cost-sensitive (under-triage x2) | 0.350 | 0.417 | 0.128 | 0.287 | 0.095 | 0.450 |

## 3 Calibration

| data | log_loss | rps | ece |
|---|---|---|---|
| development (out-of-fold) | 0.980 | 0.081 | 0.010 |
| test 2022 | 0.933 | 0.076 | 0.007 |

| level | mean predicted probability | observed frequency |
|---|---|---|
| 1 Immediate | 0.013 | 0.014 |
| 2 Emergent | 0.144 | 0.156 |
| 3 Urgent | 0.502 | 0.523 |
| 4 Semi-urgent | 0.296 | 0.277 |
| 5 Non-urgent | 0.045 | 0.030 |

## 4 Outcomes

Critical = critical care unit, operating room, cath lab, or death. Admitted = admission, observation unit or transfer. Outcome models are trained on 2015-2021 with the same arrival features and tested on 2022.

| outcome | events | score | AUC | average precision | AUC difference vs nurse |
|---|---|---|---|---|---|
| critical | 415 | nurse triage level | 0.763 (0.738 to 0.791) | 0.130 (0.104 to 0.157) | - |
| critical | 415 | triage model, predicted level (5 values) | 0.684 (0.664 to 0.706) | 0.107 (0.083 to 0.136) | -0.079 (-0.102 to -0.057) |
| critical | 415 | triage model, expected level (continuous) | 0.786 (0.765 to 0.807) | 0.204 (0.165 to 0.247) | +0.023 (-0.004 to +0.048) |
| critical | 415 | outcome model (arrival data) | 0.814 (0.788 to 0.842) | 0.222 (0.178 to 0.273) | +0.052 (+0.024 to +0.080) |
| critical | 415 | outcome model + nurse level | 0.842 (0.820 to 0.867) | 0.257 (0.211 to 0.311) | +0.079 (+0.060 to +0.098) |
| admitted | 1510 | nurse triage level | 0.730 (0.715 to 0.745) | 0.277 (0.244 to 0.308) | - |
| admitted | 1510 | triage model, predicted level (5 values) | 0.670 (0.658 to 0.681) | 0.244 (0.217 to 0.271) | -0.060 (-0.075 to -0.044) |
| admitted | 1510 | triage model, expected level (continuous) | 0.779 (0.767 to 0.792) | 0.364 (0.328 to 0.400) | +0.050 (+0.033 to +0.067) |
| admitted | 1510 | outcome model (arrival data) | 0.825 (0.813 to 0.838) | 0.486 (0.444 to 0.524) | +0.095 (+0.078 to +0.112) |
| admitted | 1510 | outcome model + nurse level | 0.844 (0.833 to 0.856) | 0.512 (0.472 to 0.551) | +0.114 (+0.101 to +0.129) |

Outcome-based under-triage (share of patients with the outcome who were given Level 3-5):

| outcome | patients | triaged by | given Level 3-5 |
|---|---|---|---|
| critical | 415 | nurse | 0.446 (0.382 to 0.511) |
| critical | 415 | model, most likely level | 0.737 (0.688 to 0.788) |
| critical | 415 | model, cost-sensitive (under-triage x2) | 0.581 (0.530 to 0.634) |
| admitted | 1510 | nurse | 0.574 (0.533 to 0.613) |
| admitted | 1510 | model, most likely level | 0.805 (0.787 to 0.824) |
| admitted | 1510 | model, cost-sensitive (under-triage x2) | 0.650 (0.626 to 0.674) |

Patients the nurse placed at Level 3 in 2022, split by the admission model's risk:

| admission risk (model) | visits | admitted_pct | critical_pct |
|---|---|---|---|
| lowest third | 1780 | 3.800 | 0.700 |
| middle third | 1780 | 10.800 | 2.100 |
| highest third | 1780 | 29.700 | 6.700 |

## 5 Fairness (2022 test set)

Triage columns use the cost-sensitive (under-triage x2) level; admission columns use the outcome model. Race/ethnicity and payer are not model inputs.

| group | visits | mean nurse level | mean model level | undertriage | overtriage | high_acuity_sensitivity | admission AUC | admission observed/expected |
|---|---|---|---|---|---|---|---|---|
| all | 10207 | 3.154 | 2.990 | 0.133 | 0.281 | 0.439 | 0.825 | 1.075 |
| age under 18 | 2046 | 3.419 | 3.256 | 0.155 | 0.308 | 0.292 | 0.811 | 1.221 |
| age 18-64 | 6070 | 3.156 | 2.977 | 0.124 | 0.287 | 0.412 | 0.802 | 1.131 |
| age 65+ | 2091 | 2.886 | 2.767 | 0.138 | 0.238 | 0.547 | 0.762 | 0.994 |
| female | 5356 | 3.157 | 2.997 | 0.122 | 0.271 | 0.419 | 0.828 | 1.067 |
| male | 4851 | 3.150 | 2.982 | 0.145 | 0.293 | 0.458 | 0.820 | 1.084 |
| non-Hispanic White | 5599 | 3.129 | 2.969 | 0.130 | 0.273 | 0.450 | 0.819 | 1.072 |
| non-Hispanic Black | 2438 | 3.180 | 2.995 | 0.141 | 0.304 | 0.453 | 0.822 | 1.027 |
| Hispanic | 1741 | 3.210 | 3.055 | 0.134 | 0.281 | 0.353 | 0.832 | 1.111 |
| non-Hispanic other | 429 | 3.096 | 2.963 | 0.135 | 0.261 | 0.494 | 0.842 | 1.234 |
| payer: private | 2519 | 3.143 | 3.022 | 0.139 | 0.250 | 0.388 | 0.811 | 1.209 |
| payer: Medicare | 2154 | 2.901 | 2.786 | 0.144 | 0.243 | 0.522 | 0.762 | 1.028 |
| payer: Medicaid/CHIP | 3950 | 3.262 | 3.065 | 0.128 | 0.307 | 0.413 | 0.826 | 1.088 |
| payer: self-pay | 519 | 3.287 | 3.064 | 0.125 | 0.329 | 0.360 | 0.795 | 0.916 |

## 6 Robustness

Feature-group ablation (development set, hospitals held out):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| all features | 0.980 | 0.081 | 0.010 | 0.370 | 0.447 | 0.418 |
| without vital signs and pain | 0.994 | 0.082 | 0.008 | 0.350 | 0.427 | 0.394 |
| without age-adjusted danger flags | 0.981 | 0.081 | 0.010 | 0.371 | 0.445 | 0.412 |
| without reason for visit | 1.117 | 0.095 | 0.024 | 0.268 | 0.243 | 0.229 |
| without arrival mode | 0.988 | 0.082 | 0.010 | 0.369 | 0.433 | 0.398 |
| without age | 0.990 | 0.082 | 0.011 | 0.366 | 0.437 | 0.396 |

Random folds vs hospital folds (development set):

| setting | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity (cost rule) |
|---|---|---|---|---|---|---|
| hospitals held out (used) | 0.980 | 0.081 | 0.010 | 0.370 | 0.447 | 0.418 |
| random folds (hospitals shared) | 0.970 | 0.080 | 0.009 | 0.383 | 0.454 | 0.421 |

Effect of pooling more years (tested on 2022):

| training years | training visits | Level 1 training visits | log_loss | rps | ece | macro_f1 | weighted_kappa | high_acuity_sensitivity |
|---|---|---|---|---|---|---|---|---|
| 2021 | 10495 | 229 | 1.016 | 0.083 | 0.069 | 0.319 | 0.349 | 0.434 |
| 2019-2021 | 33714 | 527 | 0.945 | 0.077 | 0.027 | 0.341 | 0.390 | 0.461 |
| 2017-2021 | 60127 | 852 | 0.935 | 0.076 | 0.012 | 0.351 | 0.394 | 0.447 |
| 2015-2021 | 89034 | 1166 | 0.933 | 0.076 | 0.007 | 0.358 | 0.402 | 0.439 |

Class-conditional conformal sets, thresholds from development out-of-fold probabilities, tested on 2022:

| target coverage | coverage_% | L1 coverage_% | L2 coverage_% | L3 coverage_% | L4 coverage_% | L5 coverage_% | mean set size | single-level sets_% |
|---|---|---|---|---|---|---|---|---|
| 90% | 91.270 | 99.280 | 92.160 | 90.690 | 91.440 | 91.530 | 3.610 | 1.790 |
| 80% | 81.100 | 95.680 | 82.450 | 80.690 | 80.430 | 80.780 | 2.760 | 9.270 |
