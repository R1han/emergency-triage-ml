"""Checks for the rules the results depend on. Run:  python -m pytest"""
import numpy as np
import pandas as pd

from triage import features as ft, modeling as md, train


def visit(**overrides) -> pd.DataFrame:
    """One raw NHAMCS-coded visit: a healthy adult walk-in, with any fields overridden."""
    row = {"YEAR": 2022, "HOSPCODE": 7, "IMMEDR": 3, "AGE": 40, "AGEDAYS": -7, "SEX": 1, "ARRTIME": 1305, "VDAYR": 2,
           "ARREMS": 2, "AMBTRANSFER": -7, "RESIDNCE": 1, "SEEN72": 2, "EPISODE": 1,
           "TEMPF": 986, "PULSE": 80, "RESPR": 16, "BPSYS": 120, "BPDIAS": 80, "POPCT": 98, "PAINSCALE": 3,
           "RFV1": 15450, "RFV2": -9, "RFV3": -9, "RFV4": -9, "RFV5": -9,
           **{c: 0 for c in ft.HISTORY}, "NOCHRON": 1,
           "ADMIT": -7, "DIEDED": 2, "DOA": 2, "HDSTAT": -7, "ADMITHOS": 2, "OBSHOS": 2, "TRANOTH": 2}
    return pd.DataFrame([{**row, **overrides}])


def features(**overrides) -> pd.Series:
    return ft.build_features(visit(**overrides)).iloc[0]


def test_codes_are_decoded_as_the_codebook_says():
    x = features()
    assert x.TEMPF == 98.6 and x.ARR_HOUR == 13 and x.RFV1_3D == "1545" and x.RFV1_MODULE == "1"
    assert x.AMBTRANSFER == "not_applicable" and x.RFV2_3D == "blank" and x.N_REASONS == 1
    assert features(TEMPF=998).TEMPF == 99.8                       # 998 is a real temperature ...
    doppler = features(PULSE=998)                                  # ... but "Doppler, no number" for pulse
    assert np.isnan(doppler.PULSE) and doppler.PULSE_DOPPLER == 1 and np.isnan(doppler.DANGER_HR)
    unable = features(PAINSCALE=-8)
    assert np.isnan(unable.PAINSCALE) and unable.PAIN_UNKNOWN == 1
    blank = features(BPSYS=-9, ARREMS=-9)
    assert np.isnan(blank.BPSYS) and np.isnan(blank.SHOCK_INDEX) and blank.N_VITALS_MISSING == 1 and blank.ARREMS == "blank"
    assert np.isnan(features(POPCT=30).POPCT)                      # implausible reading -> missing


def test_danger_zone_limits_depend_on_age():
    assert features(PULSE=110).DANGER_HR == 1                      # adult limit 100
    assert features(AGE=5, PULSE=130).DANGER_HR == 0               # 3-8 years: limit 140
    assert features(AGE=1, PULSE=165, RESPR=45).N_DANGER == 2      # 3 months-3 years: 160 and 40
    assert features(AGE=0, AGEDAYS=30, PULSE=170, RESPR=45).N_DANGER == 0   # under 3 months: 180 and 50
    assert features(AGE=0, AGEDAYS=200, PULSE=170).DANGER_HR == 1
    assert features(POPCT=91).DANGER_SPO2 == 1 and features(POPCT=92).DANGER_SPO2 == 0


def test_medical_history():
    none = features()
    assert none.CHF == 0 and none.N_CONDITIONS == 0                 # "none of these" is an answer
    two = features(CHF=1, HTN=1, NOCHRON=0)
    assert two.CHF == 1 and two.HTN == 1 and two.COPD == 0 and two.N_CONDITIONS == 2
    blank = features(NOCHRON=2)                                     # item left blank: unknown, not "healthy"
    assert np.isnan(blank.CHF) and np.isnan(blank.N_CONDITIONS)


def test_risk_model_metrics():
    rng = np.random.default_rng(5)
    p = rng.uniform(0.01, 0.6, 40000)
    y = rng.random(40000) < p
    slope, intercept = md.calibration_slope_intercept(y, p)
    assert abs(slope - 1) < 0.05 and abs(intercept) < 0.05
    slope_extreme, _ = md.calibration_slope_intercept(y, p ** 2 / (p ** 2 + (1 - p) ** 2))   # doubled log-odds
    assert abs(slope_extreme - 0.5) < 0.05
    y4, flag = np.array([1, 1, 0, 0]), np.array([1, 0, 1, 0])
    assert md.net_benefit(y4, flag, 0.5) == 0 and md.net_benefit(y4, flag, 0.2) == (1 - 0.25) / 4
    assert md.net_benefit(y4, y4, 0.9) == 0.5                        # a perfect rule earns the prevalence
    assert md.alert_metrics(y4, np.array([0.9, 0.2, 0.8, 0.1]), 0.5) == [0.5, 0.5, 0.5]


def test_no_forbidden_inputs():
    banned = {"PAYTYPER", "RACERETH", "INJURY72", "IMMEDR", "ADMIT", "DIEDED", "DOA", "HDSTAT", "ADMITHOS", "OBSHOS",
              "TRANOTH", "HOSPCODE", "YEAR"}
    assert not banned & set(ft.FEATURES)
    assert len(ft.FEATURES) == len(set(ft.FEATURES))


def test_labels_and_outcomes():
    d = pd.concat([visit(IMMEDR=c) for c in [1, 5, 0, 7, -8, -9]], ignore_index=True)
    assert ft.labelled(d).tolist() == [True, True, False, False, False, False]
    o = ft.outcomes(pd.concat([visit(), visit(ADMIT=1, ADMITHOS=1), visit(DIEDED=1), visit(OBSHOS=1), visit(ADMIT=6, ADMITHOS=1)],
                              ignore_index=True))
    assert o.critical.tolist() == [0, 1, 1, 0, 0] and o.admitted.tolist() == [0, 1, 0, 1, 1]
    assert ft.hospital_id(visit(YEAR=2019, HOSPCODE=12)).iloc[0] == 20190012


def test_cost_sensitive_rule():
    assert (md.cost_matrix(1.0) == md.cost_matrix(1.0).T).all()
    assert md.cost_matrix(2.0)[0, 4] == 8 and md.cost_matrix(2.0)[4, 0] == 4      # under-triage costs double
    rng = np.random.default_rng(0)
    p = rng.dirichlet(np.ones(md.K), 500)
    levels = [md.cost_sensitive_predict(p, w) for w in (1.0, 2.0, 5.0)]
    assert (levels[1] <= levels[0]).all() and (levels[2] <= levels[1]).all()      # a higher weight never lowers urgency
    assert (md.cost_sensitive_predict(np.eye(md.K), 3.0) == np.arange(md.K)).all()


def test_metrics():
    y = np.array([0, 1, 2, 3, 4, 2])
    assert md.ranked_probability_score(y, np.eye(md.K)[y]) == 0
    worst = np.eye(md.K)[[4, 4, 4, 4, 0, 4]]
    assert md.ranked_probability_score(y, worst) > md.ranked_probability_score(y, np.full((6, md.K), 0.2))
    m = md.decision_metrics(y, np.array([1, 1, 2, 2, 4, 3]))
    assert m["accuracy"] == 0.5 and m["undertriage"] == 2 / 6 and m["overtriage"] == 1 / 6
    assert m["recall_L1"] == 0 and m["high_acuity_sensitivity"] == 1.0
    assert abs(md.expected_calibration_error(y, np.eye(md.K)[y])) < 1e-12


def test_conformal_sets_reach_their_coverage():
    rng = np.random.default_rng(1)

    def sample(n):
        y = rng.integers(0, md.K, n)
        logits = rng.normal(size=(n, md.K))
        logits[np.arange(n), y] += 1.0
        return y, np.exp(logits) / np.exp(logits).sum(1, keepdims=True)

    y_cal, p_cal = sample(40000)                                    # ~8,000 per level: sampling error ~0.5 points
    y_new, p_new = sample(40000)
    sets = md.conformal_sets(p_new, md.conformal_thresholds(p_cal, y_cal, 0.10))
    for k in range(md.K):
        assert sets[y_new == k, k].mean() > 0.87


def test_hospital_folds_never_split_a_hospital():
    rng = np.random.default_rng(2)
    hospitals, y = rng.integers(0, 60, 3000), rng.integers(0, md.K, 3000)
    for tr, te in train.hospital_folds(pd.DataFrame({"x": y}), y, hospitals):
        assert not set(hospitals[tr]) & set(hospitals[te])


def test_cluster_bootstrap_is_wider_than_ignoring_hospitals():
    rng = np.random.default_rng(3)
    hospitals = np.repeat(np.arange(40), 50)
    x = rng.normal(size=40)[hospitals] + rng.normal(scale=0.1, size=2000)         # hospitals differ a lot
    est, lo, hi = md.cluster_bootstrap(np.mean, hospitals, x, n=300)
    _, lo_i, hi_i = md.cluster_bootstrap(np.mean, np.arange(2000), x, n=300)       # every visit its own cluster
    assert lo < est < hi and (hi - lo) > 3 * (hi_i - lo_i)


def test_survey_bootstrap_uses_weights_and_strata():
    rng = np.random.default_rng(6)
    strata, psu = np.repeat([1, 2], 600), np.tile(np.repeat(np.arange(6), 100), 2)
    x = np.where(strata == 1, 0.0, 10.0) + rng.normal(scale=0.5, size=1200)
    weight = np.where(strata == 1, 9.0, 1.0)                                     # stratum 1 stands for 90% of the country
    mean = lambda v, w: np.average(v, weights=w)
    est, lo, hi = md.survey_bootstrap(mean, strata, psu, weight, x, n=300)
    assert abs(est - 1.0) < 0.1 and lo < est < hi                               # weighted, not the sample mean of 5
    assert hi - lo < 0.5                                                         # both strata are in every replicate


def test_tree_models_keep_real_zeros():
    # 60 visits of each kind, so both sexes are frequent categories and the one-hot block is genuinely sparse
    d = pd.concat([visit(AGE=0, PAINSCALE=0, SEX=1)] * 60 + [visit(AGE=40, PAINSCALE=5, SEX=2)] * 60, ignore_index=True)
    packed = md.build("XGBoost", {})[0].fit(ft.build_features(d)).transform(ft.build_features(d))
    numeric = len(ft.NUMERIC_FEATURES)
    assert hasattr(packed, "indices"), "tree models must get a sparse matrix"
    assert packed[0].indices[:numeric].tolist() == list(range(numeric))          # every numeric cell is stored ...
    assert packed[0, ft.NUMERIC_FEATURES.index("AGE")] == 0                      # ... so age 0 is a value, not a gap
    assert packed[0].nnz < packed.shape[1]                                       # ... while one-hot gaps stay empty


def test_stacking_combines_models_without_seeing_held_out_labels():
    rng = np.random.default_rng(7)
    y = rng.integers(0, md.K, 1500)
    noisy = lambda scale: (lambda z: np.exp(z) / np.exp(z).sum(1, keepdims=True))(np.eye(md.K)[y] * 1.5 + rng.normal(scale=scale, size=(1500, md.K)))
    good, weak = noisy(1.0), noisy(3.0)
    folds = train.hospital_folds(pd.DataFrame({'x': y}), y, rng.integers(0, 50, 1500))
    oof, test = md.stack([good, weak], y, folds, [good[:20], weak[:20]])
    assert oof.shape == (1500, md.K) and np.allclose(oof.sum(1), 1) and np.allclose(test.sum(1), 1)
    loss = lambda p: md.probability_metrics(y, p)['log_loss']
    assert loss(oof) <= loss(good) + 0.02 and loss(oof) < loss(weak)        # about as good as the better model


def test_pipeline_learns_and_handles_unseen_codes():
    rng = np.random.default_rng(4)
    rows = []
    for _ in range(400):
        sick = rng.random() < 0.5
        rows.append(visit(IMMEDR=2 if sick else 4, PULSE=int(rng.normal(125 if sick else 75, 8)),
                          ARREMS=1 if sick else 2, RFV1=10500 if sick else 15450))
    d = pd.concat(rows, ignore_index=True)
    X, y0 = ft.build_features(d), d.IMMEDR.to_numpy() - 1
    model = md.build("Logistic Regression", {"C": 1.0}).fit(X, y0)
    assert (model.predict(X) == y0).mean() > 0.95
    new = ft.build_features(visit(RFV1=99990, SEX=2, PULSE=-9))                   # never-seen code, missing vital
    assert np.isclose(model.predict_proba(new).sum(), 1.0)
