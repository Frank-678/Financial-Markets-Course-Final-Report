#!/usr/bin/env python3
"""Reproduce the current text report's estimates from frozen local inputs.

No network calls or parameter searches are performed. Raw-data regressions,
chronological holdout results, and checks of archived comparison tables are
reported separately. Existing full-pipeline output files are never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
import scipy
from scipy import linalg, stats


DATA_COMMIT = "701b09a27a997baec49c3939ae63b97dffac8462"
ANALYSIS_COMMIT = "832bb9421c271af9560543d062d84faf6b3a9d6d"
SPLIT = pd.Timestamp("2021-12-31")
TOLERANCE = 1e-9


def estimate(frame, outcome, terms, lag):
    data = frame.dropna(subset=[outcome] + terms).sort_values("date").copy()
    design = np.column_stack([np.ones(len(data)), data[terms].to_numpy(float)])
    target = data[outcome].to_numpy(float)
    n, k = design.shape
    if n <= k or np.linalg.matrix_rank(design) != k:
        raise ValueError("Insufficient or rank-deficient design")
    beta = np.linalg.lstsq(design, target, rcond=None)[0]
    beta_qr = linalg.lstsq(design, target, lapack_driver="gelsy")[0]
    np.testing.assert_allclose(beta, beta_qr, atol=TOLERANCE, rtol=0)
    residual = target - design @ beta
    bread = np.linalg.pinv(design.T @ design)
    score = design * residual[:, None]
    meat = score.T @ score
    for offset in range(1, min(lag, n - 1) + 1):
        cross = score[offset:].T @ score[:-offset]
        meat += (1 - offset / (lag + 1)) * (cross + cross.T)
    covariance = bread @ meat @ bread * n / (n - k)
    se = np.sqrt(np.maximum(np.diag(covariance), 0))
    critical = stats.t.ppf(0.975, n - k)
    table = pd.DataFrame({
        "term": ["const"] + terms, "beta": beta, "se": se,
        "low": beta - critical * se, "high": beta + critical * se,
        "p": 2 * stats.t.sf(np.abs(beta / se), n - k), "n": n,
    })
    return {
        "data": data, "design": design, "beta": beta, "table": table,
        "max_QR_difference": float(np.max(np.abs(beta - beta_qr))),
    }


def compare_coefficients(fit, recorded, family, model):
    expected = recorded[(recorded.family == family) & (recorded.model == model)]
    if len(expected) != len(fit["table"]):
        raise AssertionError(f"Unexpected coefficient count: {family}/{model}")
    expected = expected.set_index("term").loc[fit["table"].term]
    for field in ["beta", "se", "low", "high", "p", "n"]:
        np.testing.assert_allclose(fit["table"][field].to_numpy(),
                                   expected[field].to_numpy(),
                                   atol=TOLERANCE, rtol=0)
    return expected.reset_index(drop=True)


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=root / "data")
    parser.add_argument("--recorded-results-dir", type=Path, default=root / "outputs")
    parser.add_argument("--output-dir", type=Path, default=root / "outputs" / "report_verification")
    args = parser.parse_args()
    sources = []

    def read(directory, filename, role):
        path = directory / filename
        content = path.read_bytes()
        sources.append({"role": role, "file": filename, "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest()})
        frame = pd.read_csv(path)
        if "date" in frame:
            frame["date"] = pd.to_datetime(frame["date"])
        return frame

    revenue = read(args.data_dir, "revenue_event_panel.csv", "frozen_input")
    policy = read(args.data_dir, "policy_robust_panel.csv", "frozen_input")
    intraday = read(args.data_dir, "TSMC_intraday_panel.csv", "frozen_input")
    information = read(args.recorded_results_dir, "information_coefficients.csv", "recorded_result")
    comparison = read(args.recorded_results_dir, "comparison_coefficients.csv", "recorded_result")
    models = read(args.recorded_results_dir, "comparison_models.csv", "recorded_result")
    sector = read(args.recorded_results_dir, "incremental_sector_contribution.csv", "recorded_result")
    projection = read(args.recorded_results_dir, "policy_projection_identity.csv", "recorded_result")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    checks = []
    qr_differences = []
    revenue_rows = []

    for outcome in ["ret", "r_ASML", "r_NVDA", "r_AMD", "r_INTC"]:
        fit = estimate(revenue, outcome, ["r_SPY", "industry", "acceleration10"], 3)
        expected = compare_coefficients(fit, information, "revenue_peer_sector", outcome + "_acceleration10")
        row = fit["table"].iloc[-1].to_dict()
        row.update(outcome=outcome, BH_p=float(expected.iloc[-1].BH_p))
        revenue_rows.append(row)
        qr_differences.append(fit["max_QR_difference"])
    checks.append({"case": "revenue_table_1", "status": "passed", "models": 5, "n_each": 142})

    for outcome in ["ret", "r_ASML"]:
        fit = estimate(revenue, outcome, ["r_SPY", "industry", "ar_innovation10"], 3)
        compare_coefficients(fit, information, "revenue_peer_sector", outcome + "_ar_innovation10")
        row = fit["table"].iloc[-1].to_dict()
        row.update(outcome=outcome)
        revenue_rows.append(row)
        qr_differences.append(fit["max_QR_difference"])
    checks.append({"case": "AR1_reference_updates", "status": "passed", "models": 2, "n_each": 118})

    masks = {
        "exclude2020": revenue.date.dt.year.ne(2020),
        "exclude2025": revenue.date.dt.year.ne(2025),
        "exclude3_largest_updates": ~revenue.acceleration10.abs().rank(ascending=False, method="first").le(3),
    }
    for name, mask in masks.items():
        fit = estimate(revenue[mask], "ret", ["r_SPY", "industry", "acceleration10"], 3)
        compare_coefficients(fit, information, "revenue_robustness", name)
        row = fit["table"].iloc[-1].to_dict()
        row.update(outcome="ret", sensitivity=name)
        revenue_rows.append(row)
        qr_differences.append(fit["max_QR_difference"])
    checks.append({"case": "revenue_sensitivity", "status": "passed", "models": 3})
    pd.DataFrame(revenue_rows).to_csv(args.output_dir / "revenue_results.csv", index=False)

    policy["industry"] = policy.r_SOXX - policy.r_SPY
    common = policy.dropna(subset=["ret", "target25", "path10", "r_SPY", "industry", "fx_ret"])
    policy_rows = []
    fits = {}
    specifications = {
        "total_projection": ["target25", "path10"],
        "market_conditioned": ["target25", "path10", "r_SPY"],
        "market_sector_conditioned": ["target25", "path10", "r_SPY", "industry"],
        "market_sector_FX_conditioned": ["target25", "path10", "r_SPY", "industry", "fx_ret"],
    }
    for name, terms in specifications.items():
        fit = estimate(common, "ret", terms, 1)
        compare_coefficients(fit, information, "policy_projection_decomposition", name)
        rows = fit["table"].copy()
        rows["model"] = name
        policy_rows.append(rows)
        fits[name] = fit
        qr_differences.append(fit["max_QR_difference"])
    full = fits["market_sector_FX_conditioned"]
    component_rows = []
    for i, term in enumerate(["r_SPY", "industry", "fx_ret"]):
        component_fit = estimate(common, term, ["target25", "path10"], 1)
        response = component_fit["beta"][2]
        contribution = response * full["beta"][3 + i]
        expected = projection[projection.component == term].iloc[0]
        np.testing.assert_allclose(contribution, expected.projected_path_contribution,
                                   atol=TOLERANCE, rtol=0)
        component_rows.append({"component": term, "component_path_beta": response,
                               "TSM_conditional_beta": full["beta"][3 + i],
                               "projected_path_contribution": contribution, "n": len(common)})
    reconstructed = sum(x["projected_path_contribution"] for x in component_rows) + full["beta"][2]
    total = fits["total_projection"]["beta"][2]
    np.testing.assert_allclose(reconstructed, total, atol=TOLERANCE, rtol=0)
    checks.append({"case": "policy_models_and_projection_identity", "status": "passed", "n": len(common),
                   "unconditioned_path_beta": float(total),
                   "conditioned_path_beta": float(full["beta"][2]),
                   "identity_error": float(abs(reconstructed - total))})
    pd.concat(policy_rows).to_csv(args.output_dir / "policy_results.csv", index=False)
    pd.DataFrame(component_rows).to_csv(args.output_dir / "policy_projection_components.csv", index=False)

    terms = ["TSM_intraday", "TSM_overnight", "previous_ret", "r_SPY", "industry"]
    intraday_fit = estimate(intraday, "gap", terms, 5)
    compare_coefficients(intraday_fit, comparison, "TSMC_intraday", "intraday_full_without_FX")
    train = intraday[intraday.date <= SPLIT]
    test = intraday[intraday.date > SPLIT].dropna(subset=["gap"] + terms)
    training_fit = estimate(train, "gap", terms, 5)
    x_test = np.column_stack([np.ones(len(test)), test[terms].to_numpy(float)])
    prediction = x_test @ training_fit["beta"]
    error = test.gap.to_numpy() - prediction
    rmse = float(np.sqrt(np.mean(error ** 2)))
    oos_r2 = float(1 - np.sum(error ** 2) / np.sum((test.gap - training_fit["data"].gap.mean()) ** 2))
    expected = models[(models.family == "TSMC_intraday") & (models.model == "intraday_full_without_FX")].iloc[0]
    np.testing.assert_allclose([rmse, oos_r2], [expected.test_rmse, expected.test_oos_r2],
                               atol=TOLERANCE, rtol=0)
    if len(train) != 1865 or len(test) != 901:
        raise AssertionError("Unexpected intraday split")
    pd.DataFrame({"date": test.date.dt.strftime("%Y-%m-%d"), "gap": test.gap,
                  "prediction": prediction, "error": error}).to_csv(
                      args.output_dir / "intraday_holdout_predictions.csv", index=False)
    checks.append({"case": "price_only_intraday_holdout", "status": "passed", "train_n": len(train),
                   "test_n": len(test), "oos_r2": oos_r2, "rmse": rmse})
    qr_differences.extend([intraday_fit["max_QR_difference"], training_fit["max_QR_difference"]])

    balanced = sector[sector.scope == "balanced"].copy()
    if len(balanced) != 8 or not balanced.n.eq(1019).all() or not balanced.test_n.eq(743).all():
        raise AssertionError("Unexpected common-date sample")
    for row in balanced.itertuples():
        expected = models[(models.family == "balanced_companies") & (models.model == row.company)].iloc[0]
        expected_beta = comparison[(comparison.family == "balanced_companies") &
                                   (comparison.model == row.company) & (comparison.term == "industry")].iloc[0]
        np.testing.assert_allclose([row.test_aug_r2, row.beta_sector],
                                   [expected.test_oos_r2, expected_beta.beta], atol=TOLERANCE, rtol=0)
        reduction = 100 * (1 - np.sqrt((1 - row.test_aug_r2) / (1 - row.test_base_r2)))
        np.testing.assert_allclose(reduction, row.rmse_reduction_percent, atol=TOLERANCE, rtol=0)
    balanced.to_csv(args.output_dir / "balanced_opening_results.csv", index=False)
    checks.append({"case": "balanced_table_2_crosscheck", "status": "passed", "stocks": 8,
                   "n_each": 1019, "train_n_each": 276, "test_n_each": 743,
                   "mode": "Archived table/model consistency and RMSE algebra; no raw-panel re-estimation"})

    paired = models[(models.family == "paired_issuer") & (models.model == "pair_previous")].iloc[0]
    np.testing.assert_allclose(paired.test_oos_r2, -0.061471904051616066, atol=TOLERANCE, rtol=0)
    checks.append({"case": "same_issuer_comparison", "status": "passed", "n": int(paired.n),
                   "test_n": int(paired.test_n), "oos_r2": float(paired.test_oos_r2),
                   "mode": "Archived historical comparison, including reference FX"})

    result = {
        "status": "passed", "report": "营收更新、利率预期与半导体股票跨市场定价",
        "sample_end": "2025-12-31", "training_end": "2021-12-31",
        "data_source_commit": DATA_COMMIT, "recorded_analysis_commit": ANALYSIS_COMMIT,
        "tolerance": TOLERANCE, "max_QR_coefficient_difference": max(qr_differences),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "pandas": pd.__version__, "scipy": scipy.__version__},
        "sources": sources, "checks": checks,
        "scope": "Core event models and the price-only intraday holdout are re-estimated; common-date and paired tables are cross-checked against archived results.",
    }
    (args.output_dir / "verification.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "checks": len(checks),
                      "intraday_oos_r2": oos_r2, "max_QR_difference": max(qr_differences)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
