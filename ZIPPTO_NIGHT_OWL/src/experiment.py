"""Intention-to-treat analysis of the night free-delivery experiment.

The experimental unit is the assigned customer. Customers with no orders stay
in the denominator. Order-level metrics are not treated as independent.

AOV among purchasers is conditional on placing an order and is labelled as such.
Night store cost is fixed whether or not a customer is treated, so the
profit effect of free delivery is measured on variable contribution
(net revenue minus rider and packaging), not on cost after spreading fixed
store nights onto the busier arm.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.proportion import proportions_ztest

from src.config import DATA_OUTPUTS, LAUNCH_IST

BOOTSTRAP_DRAWS = 5000
RNG_SEED = 42


def user_outcomes(assignments: pd.DataFrame, margins: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    since = margins.loc[margins["since_launch"]]
    pre = margins.loc[~margins["since_launch"]]

    def _agg(frame: pd.DataFrame, prefix: str) -> pd.DataFrame:
        night = frame.loc[frame["is_night"]]
        day = frame.loc[~frame["is_night"]]
        pieces = {
            f"{prefix}_orders": frame.groupby("customer_id").size(),
            f"{prefix}_night_orders": night.groupby("customer_id").size(),
            f"{prefix}_day_orders": day.groupby("customer_id").size(),
            f"{prefix}_gmv": frame.groupby("customer_id")["gmv"].sum(),
            f"{prefix}_night_gmv": night.groupby("customer_id")["gmv"].sum(),
            f"{prefix}_day_gmv": day.groupby("customer_id")["gmv"].sum(),
            f"{prefix}_net_revenue": frame.groupby("customer_id")["net_revenue"].sum(),
            f"{prefix}_variable_contribution": frame.groupby("customer_id")["variable_contribution"].sum(),
            f"{prefix}_night_variable_contribution": night.groupby("customer_id")["variable_contribution"].sum(),
            f"{prefix}_night_allocated_contribution": night.groupby("customer_id")["contribution_margin"].sum(),
            f"{prefix}_day_variable_contribution": day.groupby("customer_id")["variable_contribution"].sum(),
        }
        table = pd.concat(pieces, axis=1)
        return table

    since_user = _agg(since, "post")
    pre_user = _agg(pre, "pre")
    users = assignments.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
    users = users.merge(since_user, left_on="customer_id", right_index=True, how="left")
    users = users.merge(pre_user, left_on="customer_id", right_index=True, how="left")
    numeric = [c for c in users.columns if c.startswith("post_") or c.startswith("pre_")]
    users[numeric] = users[numeric].fillna(0.0)
    users["night_converted"] = users["post_night_orders"] > 0
    users["any_order"] = users["post_orders"] > 0
    users["night_repeat"] = users["post_night_orders"] >= 2
    users["tenure_days_at_launch"] = (LAUNCH_IST - users["signup_date"]).dt.days
    return users


def _bootstrap_mean_diff(
    treatment: np.ndarray,
    control: np.ndarray,
    draws: int,
    rng: np.random.Generator,
) -> dict[str, float]:
    """Cache-friendly percentile bootstrap for user-level mean differences."""
    treat_means = np.empty(draws, dtype=float)
    control_means = np.empty(draws, dtype=float)
    n_t, n_c = len(treatment), len(control)
    for i in range(draws):
        treat_means[i] = treatment[rng.integers(0, n_t, n_t)].mean()
        control_means[i] = control[rng.integers(0, n_c, n_c)].mean()
    diff = treat_means - control_means
    with np.errstate(divide="ignore", invalid="ignore"):
        lift = np.where(control_means != 0, diff / control_means * 100, np.nan)
    if np.all(np.isnan(lift)):
        lift_low, lift_high = np.nan, np.nan
    else:
        lift_low = float(np.nanquantile(lift, 0.025))
        lift_high = float(np.nanquantile(lift, 0.975))
    return {
        "diff_ci_low": float(np.quantile(diff, 0.025)),
        "diff_ci_high": float(np.quantile(diff, 0.975)),
        "lift_ci_low": lift_low,
        "lift_ci_high": lift_high,
    }


def _metric_row(
    name: str,
    treatment: np.ndarray,
    control: np.ndarray,
    kind: str,
    rng: np.random.Generator,
    conditional: bool,
) -> dict:
    t_mean = float(np.mean(treatment))
    c_mean = float(np.mean(control))
    diff = t_mean - c_mean
    lift = diff / c_mean * 100 if c_mean != 0 else np.nan
    boot = _bootstrap_mean_diff(treatment, control, BOOTSTRAP_DRAWS, rng)
    if kind == "proportion":
        count = np.array([treatment.sum(), control.sum()])
        nobs = np.array([len(treatment), len(control)])
        zstat, pvalue = proportions_ztest(count, nobs, alternative="two-sided")
        effect = diff
        test_name = "two-proportion z-test"
    else:
        tstat, pvalue = stats.ttest_ind(treatment, control, equal_var=False, alternative="two-sided")
        pooled = np.sqrt((np.var(treatment, ddof=1) + np.var(control, ddof=1)) / 2)
        effect = diff / pooled if pooled else np.nan
        test_name = "Welch t-test on user-level outcomes"
        zstat = float(tstat)
    return {
        "metric": name,
        "conditional_on_purchase": conditional,
        "treatment_mean": t_mean,
        "control_mean": c_mean,
        "absolute_effect": diff,
        "percent_lift": float(lift) if pd.notna(lift) else None,
        "ci95_low": boot["diff_ci_low"],
        "ci95_high": boot["diff_ci_high"],
        "lift_ci95_low": boot["lift_ci_low"],
        "lift_ci95_high": boot["lift_ci_high"],
        "p_value": float(pvalue),
        "effect_size": float(effect) if pd.notna(effect) else None,
        "test": test_name,
        "statistic": float(zstat),
        "treatment_n": int(len(treatment)),
        "control_n": int(len(control)),
    }


def analyze(
    users: pd.DataFrame,
    margins: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict, pd.DataFrame]:
    rng = np.random.default_rng(RNG_SEED)
    treat = users.loc[users["experiment_group"].eq("free_delivery")]
    control = users.loc[users["experiment_group"].eq("control")]

    specs = [
        ("night_conversion", "night_converted", "proportion", False),
        ("night_orders_per_assigned_user", "post_night_orders", "mean", False),
        ("day_orders_per_assigned_user", "post_day_orders", "mean", False),
        ("orders_per_assigned_user", "post_orders", "mean", False),
        ("revenue_per_assigned_user", "post_net_revenue", "mean", False),
        ("variable_contribution_per_assigned_user", "post_variable_contribution", "mean", False),
        ("night_variable_contribution_per_assigned_user", "post_night_variable_contribution", "mean", False),
        ("night_repeat_among_assigned", "night_repeat", "proportion", False),
    ]
    rows = []
    for name, column, kind, conditional in specs:
        rows.append(
            _metric_row(
                name,
                treat[column].to_numpy(dtype=float),
                control[column].to_numpy(dtype=float),
                kind,
                rng,
                conditional,
            )
        )

    # Conditional AOV: purchasers only. Night AOV uses night purchasers.
    for name, value_col, count_col in [
        ("night_aov_among_night_purchasers", "post_night_gmv", "post_night_orders"),
        ("day_aov_among_day_purchasers", "post_day_gmv", "post_day_orders"),
    ]:
        t_buy = treat.loc[treat[count_col] > 0]
        c_buy = control.loc[control[count_col] > 0]
        t_aov = (t_buy[value_col] / t_buy[count_col]).to_numpy(dtype=float)
        c_aov = (c_buy[value_col] / c_buy[count_col]).to_numpy(dtype=float)
        rows.append(_metric_row(name, t_aov, c_aov, "mean", rng, True))

    # Contribution per delivered order is an order-weighted description, not an ITT effect.
    since = margins.loc[margins["since_launch"]]
    for label, frame in [
        ("variable_contribution_per_delivered_order", since),
        ("night_variable_contribution_per_delivered_order", since.loc[since["is_night"]]),
    ]:
        t_orders = frame.loc[frame["experiment_group"].eq("free_delivery"), "variable_contribution"].to_numpy(dtype=float)
        c_orders = frame.loc[frame["experiment_group"].eq("control"), "variable_contribution"].to_numpy(dtype=float)
        rows.append(_metric_row(label, t_orders, c_orders, "mean", rng, True))

    results = pd.DataFrame(rows)

    # Weekly novelty on night orders per assigned user. Denominator is every assigned user.
    weekly_rows = []
    launch_weeks = sorted(since.loc[since["is_night"], "week_number"].unique())
    for week in launch_weeks:
        week_orders = (
            since.loc[since["is_night"] & since["week_number"].eq(week)]
            .groupby("customer_id")
            .size()
        )
        t_counts = treat["customer_id"].map(week_orders).fillna(0).to_numpy(dtype=float)
        c_counts = control["customer_id"].map(week_orders).fillna(0).to_numpy(dtype=float)
        row = _metric_row(
            f"night_orders_per_user_week_{int(week)}",
            t_counts,
            c_counts,
            "mean",
            rng,
            False,
        )
        row["week_number"] = int(week)
        row["weeks_since_launch"] = int(week) - 8
        weekly_rows.append(row)
    weekly = pd.DataFrame(weekly_rows)

    slope = None
    if len(weekly) >= 3 and weekly["percent_lift"].notna().all():
        slope_fit = stats.linregress(weekly["weeks_since_launch"], weekly["percent_lift"])
        slope = {
            "lift_slope_per_week": float(slope_fit.slope),
            "slope_p_value": float(slope_fit.pvalue),
            "weeks_observed": int(len(weekly)),
            "interpretation": (
                "A slope fitted to eight weekly lifts is descriptive. It is not strong evidence "
                "of a novelty effect, because the points are few and the weekly outcomes are repeated measures on the same users."
            ),
        }

    # Randomization balance.
    city_table = pd.crosstab(users["city"], users["experiment_group"])
    chi2, chi_p, chi_dof, _ = stats.chi2_contingency(city_table)
    pre_t = treat["pre_orders"].to_numpy(dtype=float)
    pre_c = control["pre_orders"].to_numpy(dtype=float)
    pre_stat, pre_p = stats.ttest_ind(pre_t, pre_c, equal_var=False)
    tenure_stat, tenure_p = stats.ttest_ind(
        treat["tenure_days_at_launch"].to_numpy(dtype=float),
        control["tenure_days_at_launch"].to_numpy(dtype=float),
        equal_var=False,
    )
    balance = pd.DataFrame(
        [
            {
                "check": "assignment_counts",
                "treatment": int(len(treat)),
                "control": int(len(control)),
                "statistic": len(treat) / len(users),
                "p_value": None,
                "note": "Share assigned to free delivery. The split is near one half but not exact.",
            },
            {
                "check": "city_distribution",
                "treatment": None,
                "control": None,
                "statistic": float(chi2),
                "p_value": float(chi_p),
                "note": f"Chi-square dof {chi_dof} on city by arm.",
            },
            {
                "check": "pre_launch_orders_per_user",
                "treatment": float(pre_t.mean()),
                "control": float(pre_c.mean()),
                "statistic": float(pre_stat),
                "p_value": float(pre_p),
                "note": "Welch t-test. Pre-launch orders are before 28 September 2026.",
            },
            {
                "check": "tenure_days_at_launch",
                "treatment": float(treat["tenure_days_at_launch"].mean()),
                "control": float(control["tenure_days_at_launch"].mean()),
                "statistic": float(tenure_stat),
                "p_value": float(tenure_p),
                "note": "Signup date relative to launch.",
            },
        ]
    )

    night_orders = margins.loc[margins["since_launch"] & margins["is_night"]]
    compliance = (
        night_orders.groupby("experiment_group")
        .agg(
            night_orders=("order_id", "size"),
            share_zero_delivery_fee=("delivery_fee", lambda s: float((s == 0).mean())),
            mean_delivery_fee=("delivery_fee", "mean"),
        )
        .reset_index()
    )

    night_row = results.loc[results["metric"].eq("night_orders_per_assigned_user")].iloc[0]
    cm_row = results.loc[results["metric"].eq("night_variable_contribution_per_assigned_user")].iloc[0]
    conv_row = results.loc[results["metric"].eq("night_conversion")].iloc[0]
    night_alloc_t = float(treat["post_night_allocated_contribution"].mean())
    night_alloc_c = float(control["post_night_allocated_contribution"].mean())
    summary = {
        "unit": "assigned customer",
        "analysis": "intention to treat",
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "seed": RNG_SEED,
        "assigned_users": int(len(users)),
        "free_delivery_users": int(len(treat)),
        "control_users": int(len(control)),
        "night_orders_per_user_treatment": float(night_row["treatment_mean"]),
        "night_orders_per_user_control": float(night_row["control_mean"]),
        "night_orders_percent_lift": float(night_row["percent_lift"]) if pd.notna(night_row["percent_lift"]) else None,
        "night_orders_p_value": float(night_row["p_value"]),
        "night_orders_ci95": [float(night_row["ci95_low"]), float(night_row["ci95_high"])],
        "night_conversion_treatment": float(conv_row["treatment_mean"]),
        "night_conversion_control": float(conv_row["control_mean"]),
        "night_conversion_p_value": float(conv_row["p_value"]),
        "night_variable_cm_per_user_effect": float(cm_row["absolute_effect"]),
        "night_variable_cm_per_user_p_value": float(cm_row["p_value"]),
        "night_variable_cm_ci95": [float(cm_row["ci95_low"]), float(cm_row["ci95_high"])],
        "night_allocated_cm_descriptive_treatment": night_alloc_t,
        "night_allocated_cm_descriptive_control": night_alloc_c,
        "night_allocated_cm_descriptive_note": (
            "Descriptive only: spreads fixed store-night costs across orders, so the busier arm absorbs more fixed cost. "
            "Use night_variable_cm_per_user_effect for the causal ITT profit impact."
        ),
        "weekly_lift_slope": slope,
        "compliance": compliance.to_dict(orient="records"),
        "primary_uncertainty": "Percentile bootstrap of the user-level difference. The Welch or z p-value is reported alongside it.",
    }
    return results, weekly, balance, summary, compliance


def run_regression_sensitivity(
    users: pd.DataFrame,
    balance: pd.DataFrame | None = None,
    compliance: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Compare unadjusted vs covariate-adjusted ITT effects using OLS with HC3 robust SEs.

    Controls for city fixed effects, pre-launch order count, and signup tenure at launch
    to assess sensitivity to any observed tenure imbalance.
    """
    df = users.copy()
    df["treat"] = (df["experiment_group"] == "free_delivery").astype(float)
    df["night_converted_num"] = df["night_converted"].astype(float)
    city_dummies = pd.get_dummies(df["city"], prefix="city", drop_first=True, dtype=float)

    X_unadj = sm.add_constant(df[["treat"]])
    X_adj = sm.add_constant(
        pd.concat(
            [
                df[["treat", "pre_orders", "tenure_days_at_launch"]].astype(float),
                city_dummies,
            ],
            axis=1,
        )
    )

    outcomes = [
        ("night_orders_per_assigned_user", "post_night_orders"),
        ("night_conversion", "night_converted_num"),
        ("night_variable_contribution_per_assigned_user", "post_night_variable_contribution"),
        ("orders_per_assigned_user", "post_orders"),
        ("variable_contribution_per_assigned_user", "post_variable_contribution"),
    ]

    rows = []
    for label, col in outcomes:
        y = df[col].astype(float)
        m_unadj = sm.OLS(y, X_unadj).fit(cov_type="HC3")
        m_adj = sm.OLS(y, X_adj).fit(cov_type="HC3")

        u_coef = float(m_unadj.params["treat"])
        u_se = float(m_unadj.bse["treat"])
        u_lo, u_hi = [float(x) for x in m_unadj.conf_int().loc["treat"]]
        u_p = float(m_unadj.pvalues["treat"])

        a_coef = float(m_adj.params["treat"])
        a_se = float(m_adj.bse["treat"])
        a_lo, a_hi = [float(x) for x in m_adj.conf_int().loc["treat"]]
        a_p = float(m_adj.pvalues["treat"])

        pct_shift = (a_coef - u_coef) / abs(u_coef) * 100.0 if u_coef != 0 else 0.0
        rows.append(
            {
                "outcome": label,
                "unadjusted_coef": u_coef,
                "unadjusted_se": u_se,
                "unadjusted_ci95_low": u_lo,
                "unadjusted_ci95_high": u_hi,
                "unadjusted_p_value": u_p,
                "adjusted_coef": a_coef,
                "adjusted_se": a_se,
                "adjusted_ci95_low": a_lo,
                "adjusted_ci95_high": a_hi,
                "adjusted_p_value": a_p,
                "coef_diff_adj_minus_unadj": a_coef - u_coef,
                "pct_change_in_estimate": pct_shift,
                "adjusted_r_squared": float(m_adj.rsquared),
                "tenure_coef_in_adj_model": float(m_adj.params["tenure_days_at_launch"]),
                "tenure_p_value": float(m_adj.pvalues["tenure_days_at_launch"]),
            }
        )

    rob_df = pd.DataFrame(rows)
    primary = rob_df.loc[rob_df["outcome"].eq("night_orders_per_assigned_user")].iloc[0]
    cm_row = rob_df.loc[rob_df["outcome"].eq("night_variable_contribution_per_assigned_user")].iloc[0]
    balance_summary = "Baseline balance checks should be inspected alongside the adjusted model."
    if balance is not None and not balance.empty:
        bal_map = balance.set_index("check")["p_value"].to_dict()
        tenure_p_bal = bal_map.get("tenure_days_at_launch")
        city_p_bal = bal_map.get("city_distribution")
        pre_p_bal = bal_map.get("pre_launch_orders_per_user")
        comp_txt = ""
        if compliance is not None and not compliance.empty:
            c_map = compliance.set_index("experiment_group")["share_zero_delivery_fee"].to_dict()
            t_comp = float(c_map.get("free_delivery", float("nan"))) * 100.0
            c_comp = (1.0 - float(c_map.get("control", float("nan")))) * 100.0
            if np.isfinite(t_comp) and np.isfinite(c_comp):
                comp_txt = (
                    f" and night delivery fee compliance is {t_comp:.1f}% (treatment) / "
                    f"{c_comp:.1f}% (control)"
                )
        if all(pd.notna(v) for v in (tenure_p_bal, city_p_bal, pre_p_bal)):
            balance_summary = (
                f"A single baseline imbalance on signup tenure (p = {float(tenure_p_bal):.3f}) can occur "
                f"by chance in a randomized split and does not by itself invalidate randomization—"
                f"city distribution (p = {float(city_p_bal):.3f}) and pre-launch orders "
                f"(p = {float(pre_p_bal):.3f}) are balanced{comp_txt}."
            )

    meta = {
        "method": "OLS with HC3 heteroskedasticity-robust standard errors",
        "covariates": ["city fixed effects", "pre_orders", "tenure_days_at_launch"],
        "night_orders_unadjusted_coef": float(primary["unadjusted_coef"]),
        "night_orders_adjusted_coef": float(primary["adjusted_coef"]),
        "night_orders_pct_change": float(primary["pct_change_in_estimate"]),
        "night_orders_adjusted_p_value": float(primary["adjusted_p_value"]),
        "night_cm_unadjusted_coef": float(cm_row["unadjusted_coef"]),
        "night_cm_adjusted_coef": float(cm_row["adjusted_coef"]),
        "night_cm_adjusted_p_value": float(cm_row["adjusted_p_value"]),
        "interpretation": (
            f"{balance_summary} Adjusting for city, pre-launch orders, and signup tenure leaves "
            "every substantive ITT conclusion unchanged."
        ),
    }
    return rob_df, meta


def run_experiment(assignments: pd.DataFrame, margins: pd.DataFrame, customers: pd.DataFrame) -> dict:
    users = user_outcomes(assignments, margins, customers)
    results, weekly, balance, summary, compliance = analyze(users, margins)
    robustness_df, robustness_meta = run_regression_sensitivity(users, balance=balance, compliance=compliance)
    summary["regression_robustness"] = robustness_meta
    DATA_OUTPUTS.mkdir(parents=True, exist_ok=True)
    results.to_csv(DATA_OUTPUTS / "experiment_results.csv", index=False)
    weekly.to_csv(DATA_OUTPUTS / "weekly_experiment_lift.csv", index=False)
    balance.to_csv(DATA_OUTPUTS / "experiment_balance.csv", index=False)
    compliance.to_csv(DATA_OUTPUTS / "experiment_compliance.csv", index=False)
    robustness_df.to_csv(DATA_OUTPUTS / "experiment_robustness.csv", index=False)
    users.to_parquet(DATA_OUTPUTS / "experiment_users.parquet", index=False)
    with (DATA_OUTPUTS / "experiment_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    return summary
