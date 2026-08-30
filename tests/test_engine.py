"""Hand-checkable tests for the deterministic finance engine.

These tests exist to prove the math is right, not just that the code runs.
Where possible, expected values are computed inline with plain arithmetic
so a reviewer can verify them by hand against the assertions.
"""

from __future__ import annotations

import math

import pytest

from src.engine import (
    adoption_for_month,
    build_assumptions_register,
    build_business_case,
    compute_scenario,
    monthly_discount_rate,
)
from src.models import BusinessCaseInputs


def make_inputs(**overrides) -> BusinessCaseInputs:
    defaults = dict(
        use_case_name="Test use case",
        description="A test use case for unit tests.",
        roles_affected=["Testers"],
        baseline_hours_per_unit=4.0,
        monthly_volume=100.0,
        labor_cost_per_hour=50.0,
        one_time_implementation_cost=40000.0,
        ongoing_monthly_tech_cost=1000.0,
        timeline_months_to_go_live=2,
        savings_pct_per_unit=0.40,
        horizon_months=36,
        discount_rate_annual=0.08,
    )
    defaults.update(overrides)
    return BusinessCaseInputs(**defaults)


# ---------------------------------------------------------------------------
# Full adoption, no ramp: everything should be exactly hand-computable.
# ---------------------------------------------------------------------------

def test_full_adoption_no_ramp_monthly_savings_matches_hand_calculation():
    # timeline=0 (go live immediately), ramp = 100% from month 1 onward.
    inputs = make_inputs(
        timeline_months_to_go_live=0,
        ramp_schedule={1: 1.0},
        baseline_hours_per_unit=4.0,
        monthly_volume=100.0,
        savings_pct_per_unit=0.40,
        labor_cost_per_hour=50.0,
        ongoing_monthly_tech_cost=1000.0,
        one_time_implementation_cost=40000.0,
    )
    scenario = compute_scenario(inputs, "expected", savings_multiplier=1.0, ramp_speed=1.0)

    # Hand calculation:
    # hours saved/month = 100 units * 4 hours * 100% adoption * 40% savings = 160 hours
    # $ savings/month   = 160 hours * $50/hour = $8,000
    # net cash flow/month (after go-live) = $8,000 - $1,000 = $7,000
    month_1 = scenario.monthly_results[1]
    assert month_1.hours_saved == pytest.approx(160.0)
    assert month_1.dollar_savings == pytest.approx(8000.0)
    assert month_1.net_cash_flow == pytest.approx(7000.0)

    # Month 0 is just the one-time implementation cost.
    month_0 = scenario.monthly_results[0]
    assert month_0.net_cash_flow == pytest.approx(-40000.0)
    assert month_0.cumulative_cash_flow == pytest.approx(-40000.0)

    # Cumulative after month 1 = -40,000 + 7,000 = -33,000
    assert month_1.cumulative_cash_flow == pytest.approx(-33000.0)


def test_payback_period_matches_hand_calculation():
    inputs = make_inputs(
        timeline_months_to_go_live=0,
        ramp_schedule={1: 1.0},
        baseline_hours_per_unit=4.0,
        monthly_volume=100.0,
        savings_pct_per_unit=0.40,
        labor_cost_per_hour=50.0,
        ongoing_monthly_tech_cost=1000.0,
        one_time_implementation_cost=40000.0,
    )
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)

    # Net cash flow per month after go-live = $7,000/month.
    # Starting from -$40,000 at month 0, cumulative crosses zero when
    # -40000 + 7000*n >= 0  =>  n >= 40000/7000 = 5.714... => n = 6
    expected_payback_month = math.ceil(40000 / 7000)
    assert scenario.payback_month == expected_payback_month == 6

    # Sanity check directly against the computed series.
    cumulative_by_month = {r.month: r.cumulative_cash_flow for r in scenario.monthly_results}
    assert cumulative_by_month[5] < 0
    assert cumulative_by_month[6] >= 0


def test_monthly_net_cash_flow_before_golive_is_just_negative_tech_cost():
    inputs = make_inputs(timeline_months_to_go_live=3, ongoing_monthly_tech_cost=1200.0)
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)

    for month in (1, 2, 3):
        row = scenario.monthly_results[month]
        assert row.dollar_savings == pytest.approx(0.0)
        assert row.net_cash_flow == pytest.approx(-1200.0)


# ---------------------------------------------------------------------------
# NPV
# ---------------------------------------------------------------------------

def test_npv_formula_matches_manual_computation():
    inputs = make_inputs(
        timeline_months_to_go_live=0,
        ramp_schedule={1: 1.0},
        horizon_months=3,
        discount_rate_annual=0.08,
        baseline_hours_per_unit=4.0,
        monthly_volume=100.0,
        savings_pct_per_unit=0.40,
        labor_cost_per_hour=50.0,
        ongoing_monthly_tech_cost=1000.0,
        one_time_implementation_cost=40000.0,
    )
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)

    monthly_rate = (1.08) ** (1 / 12) - 1
    # Month 0: -40000, months 1-3: +7000 each (7000 = 8000 savings - 1000 tech cost)
    manual_npv = (
        -40000 / (1 + monthly_rate) ** 0
        + 7000 / (1 + monthly_rate) ** 1
        + 7000 / (1 + monthly_rate) ** 2
        + 7000 / (1 + monthly_rate) ** 3
    )
    assert scenario.npv == pytest.approx(manual_npv, rel=1e-9)
    assert monthly_discount_rate(0.08) == pytest.approx(monthly_rate)


def test_npv_of_zero_cost_zero_savings_is_zero():
    inputs = make_inputs(
        one_time_implementation_cost=0.0,
        ongoing_monthly_tech_cost=0.0,
        monthly_volume=0.0,
    )
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)
    assert scenario.npv == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# Sensitivity scenarios: ordering must hold.
# ---------------------------------------------------------------------------

def test_sensitivity_scenarios_are_ordered_conservative_lt_expected_lt_aggressive():
    inputs = make_inputs()
    result = build_business_case(inputs)
    by_name = {s.name: s for s in result.scenarios}

    assert by_name["conservative"].roi_3yr < by_name["expected"].roi_3yr
    assert by_name["expected"].roi_3yr < by_name["aggressive"].roi_3yr

    # Conservative should also pay back no sooner than expected, and
    # aggressive no later than expected (faster ramp + higher savings).
    if by_name["conservative"].payback_month is not None and by_name["expected"].payback_month is not None:
        assert by_name["conservative"].payback_month >= by_name["expected"].payback_month
    if by_name["aggressive"].payback_month is not None and by_name["expected"].payback_month is not None:
        assert by_name["aggressive"].payback_month <= by_name["expected"].payback_month


def test_scenarios_share_one_implementation_only_parameters_differ():
    inputs = make_inputs()
    conservative = compute_scenario(inputs, "conservative", 0.70, 0.70)
    expected = compute_scenario(inputs, "expected", 1.00, 1.00)
    aggressive = compute_scenario(inputs, "aggressive", 1.20, 1.30)

    # Same function, different parameters -> different totals.
    assert conservative.total_savings_3yr < expected.total_savings_3yr < aggressive.total_savings_3yr
    # All three scenarios share identical cost totals (costs don't scale with savings multiplier).
    assert conservative.total_costs_3yr == pytest.approx(expected.total_costs_3yr)
    assert expected.total_costs_3yr == pytest.approx(aggressive.total_costs_3yr)


# ---------------------------------------------------------------------------
# Adoption ramp interpolation
# ---------------------------------------------------------------------------

def test_adoption_ramp_interpolates_linearly_between_points():
    ramp = {1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}
    # Halfway between month 1 (20%) and month 3 (50%) is month 2 -> 35%.
    assert adoption_for_month(2, ramp) == pytest.approx(0.35)
    # Before go-live / month 0 or earlier -> 0.
    assert adoption_for_month(0, ramp) == pytest.approx(0.0)
    assert adoption_for_month(-1, ramp) == pytest.approx(0.0)
    # Beyond the last defined point -> flat at last value.
    assert adoption_for_month(24, ramp) == pytest.approx(0.95)


def test_ramp_speed_multiplier_accelerates_and_decelerates_adoption():
    ramp = {1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}
    normal = adoption_for_month(3, ramp, ramp_speed=1.0)
    faster = adoption_for_month(3, ramp, ramp_speed=1.3)
    slower = adoption_for_month(3, ramp, ramp_speed=0.7)
    assert faster > normal > slower


# ---------------------------------------------------------------------------
# Assumptions register
# ---------------------------------------------------------------------------

def test_assumptions_register_captures_every_input():
    inputs = make_inputs()
    assumptions = build_assumptions_register(inputs)
    labels = {a.label for a in assumptions}
    expected_labels = {
        "Use case",
        "Description",
        "Roles affected",
        "Baseline effort per unit (hours)",
        "Monthly volume (units)",
        "Fully-loaded labor cost ($/hour)",
        "One-time implementation cost ($)",
        "Ongoing monthly tech/subscription cost ($)",
        "Implementation timeline (months to go live)",
        "Expected time savings per unit",
        "Adoption ramp (post go-live)",
        "Projection horizon (months)",
        "Annual discount rate (for NPV)",
        "Sensitivity scenarios",
    }
    assert expected_labels.issubset(labels)
    # Values should be human-readable strings, not raw floats.
    use_case_row = next(a for a in assumptions if a.label == "Use case")
    assert use_case_row.value == "Test use case"


def test_build_business_case_returns_three_scenarios_and_assumptions():
    inputs = make_inputs()
    result = build_business_case(inputs)
    assert {s.name for s in result.scenarios} == {"conservative", "expected", "aggressive"}
    assert len(result.assumptions) >= 10
    assert result.expected().name == "expected"
