"""Hand-checkable tests for the deterministic finance engine.

These tests exist to prove the math is right, not just that the code runs.
Where possible, expected values are computed inline with plain arithmetic
so a reviewer can verify them by hand against the assertions.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from src.engine import (
    SCENARIO_DEFINITIONS,
    adoption_for_month,
    build_assumptions_register,
    build_business_case,
    compute_scenario,
    monthly_discount_rate,
)
from src.models import BusinessCaseInputs

SAMPLE_USE_CASES_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "synthetic" / "sample_use_cases.json"
)

REQUIRED_USE_CASE_FIELDS = {
    "use_case_name",
    "business_function",
    "description",
    "roles_affected",
    "baseline_hours_per_unit",
    "monthly_volume",
    "labor_cost_per_hour",
    "one_time_implementation_cost",
    "ongoing_monthly_tech_cost",
    "timeline_months_to_go_live",
    "savings_pct_per_unit",
    "ramp_schedule",
    "discount_rate_annual",
}


def load_sample_use_cases() -> list[dict]:
    with open(SAMPLE_USE_CASES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def use_case_to_inputs(case: dict) -> BusinessCaseInputs:
    return BusinessCaseInputs(
        use_case_name=case["use_case_name"],
        description=case["description"],
        roles_affected=case["roles_affected"],
        baseline_hours_per_unit=case["baseline_hours_per_unit"],
        monthly_volume=case["monthly_volume"],
        labor_cost_per_hour=case["labor_cost_per_hour"],
        one_time_implementation_cost=case["one_time_implementation_cost"],
        ongoing_monthly_tech_cost=case["ongoing_monthly_tech_cost"],
        timeline_months_to_go_live=case["timeline_months_to_go_live"],
        savings_pct_per_unit=case["savings_pct_per_unit"],
        ramp_schedule={int(m): p for m, p in case["ramp_schedule"].items()},
        discount_rate_annual=case.get("discount_rate_annual", 0.08),
    )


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

def test_sensitivity_scenarios_are_ordered_conservative_lt_expected_lt_upside():
    inputs = make_inputs()
    result = build_business_case(inputs)
    by_name = {s.name: s for s in result.scenarios}

    assert by_name["conservative"].roi_3yr < by_name["expected"].roi_3yr
    assert by_name["expected"].roi_3yr < by_name["upside"].roi_3yr

    # Conservative should also pay back no sooner than expected, and
    # upside no later than expected (faster ramp + higher savings).
    if by_name["conservative"].payback_month is not None and by_name["expected"].payback_month is not None:
        assert by_name["conservative"].payback_month >= by_name["expected"].payback_month
    if by_name["upside"].payback_month is not None and by_name["expected"].payback_month is not None:
        assert by_name["upside"].payback_month <= by_name["expected"].payback_month


def test_scenarios_share_one_implementation_only_parameters_differ():
    inputs = make_inputs()
    conservative = compute_scenario(inputs, "conservative", 0.70, 0.70)
    expected = compute_scenario(inputs, "expected", 1.00, 1.00)
    upside = compute_scenario(inputs, "upside", 1.20, 1.30)

    # Same function, different parameters -> different totals.
    assert conservative.total_savings_3yr < expected.total_savings_3yr < upside.total_savings_3yr
    # All three scenarios share identical cost totals (costs don't scale with savings multiplier).
    assert conservative.total_costs_3yr == pytest.approx(expected.total_costs_3yr)
    assert expected.total_costs_3yr == pytest.approx(upside.total_costs_3yr)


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
    assert {s.name for s in result.scenarios} == {"conservative", "expected", "upside"}
    assert len(result.assumptions) >= 10
    assert result.expected().name == "expected"


# ---------------------------------------------------------------------------
# Scenario definitions: exactly 3 named scenarios, "upside" not "aggressive".
# ---------------------------------------------------------------------------

def test_scenario_definitions_are_exactly_three_named_conservative_expected_upside():
    names = [name for name, _mult, _ramp in SCENARIO_DEFINITIONS]
    assert len(SCENARIO_DEFINITIONS) == 3
    assert names == ["conservative", "expected", "upside"]
    # Guard against regressing the deck-metric rename back to "aggressive".
    assert "aggressive" not in names


def test_assumptions_register_sensitivity_row_uses_upside_label_not_aggressive():
    inputs = make_inputs()
    assumptions = build_assumptions_register(inputs)
    sensitivity_row = next(a for a in assumptions if a.label == "Sensitivity scenarios")
    assert "Upside" in sensitivity_row.value
    assert "aggressive" not in sensitivity_row.value.lower()


def test_compute_scenario_month_zero_is_always_negative_implementation_cost_for_every_scenario():
    inputs = make_inputs(one_time_implementation_cost=40000.0)
    for name, multiplier, ramp_speed in SCENARIO_DEFINITIONS:
        scenario = compute_scenario(inputs, name, multiplier, ramp_speed)
        month_0 = scenario.monthly_results[0]
        # Month 0 is implementation cost only, independent of the savings
        # multiplier or ramp speed that distinguishes the three scenarios.
        assert month_0.net_cash_flow == pytest.approx(-40000.0)
        assert month_0.adoption_pct == 0.0


# ---------------------------------------------------------------------------
# Payback edge cases
# ---------------------------------------------------------------------------

def test_payback_month_is_none_when_savings_never_recover_implementation_cost():
    inputs = make_inputs(
        timeline_months_to_go_live=0,
        ramp_schedule={1: 1.0},
        baseline_hours_per_unit=1.0,
        monthly_volume=1.0,
        savings_pct_per_unit=0.10,
        labor_cost_per_hour=10.0,
        ongoing_monthly_tech_cost=5000.0,
        one_time_implementation_cost=1_000_000.0,
        horizon_months=12,
    )
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)
    assert scenario.payback_month is None
    assert scenario.monthly_results[-1].cumulative_cash_flow < 0


def test_roi_3yr_is_zero_not_a_division_error_when_total_costs_are_zero():
    inputs = make_inputs(
        one_time_implementation_cost=0.0,
        ongoing_monthly_tech_cost=0.0,
        monthly_volume=0.0,
    )
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)
    assert scenario.total_costs_3yr == pytest.approx(0.0)
    assert scenario.roi_3yr == 0.0


def test_horizon_of_zero_months_produces_only_the_implementation_month():
    inputs = make_inputs(horizon_months=0, one_time_implementation_cost=20000.0)
    scenario = compute_scenario(inputs, "expected", 1.0, 1.0)
    assert len(scenario.monthly_results) == 1
    assert scenario.npv == pytest.approx(-20000.0)
    assert scenario.payback_month is None  # never turns non-negative


# ---------------------------------------------------------------------------
# Adoption ramp interpolation edge cases
# ---------------------------------------------------------------------------

def test_adoption_for_month_exact_boundary_points_return_defined_values_not_interpolated():
    ramp = {1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}
    # Landing exactly on a defined ramp point should return that exact value.
    assert adoption_for_month(1, ramp) == pytest.approx(0.20)
    assert adoption_for_month(3, ramp) == pytest.approx(0.50)
    assert adoption_for_month(6, ramp) == pytest.approx(0.80)
    assert adoption_for_month(12, ramp) == pytest.approx(0.95)


def test_adoption_for_month_interpolates_between_later_ramp_points():
    ramp = {1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}
    # Halfway between month 6 (80%) and month 12 (95%) is month 9 -> 87.5%.
    assert adoption_for_month(9, ramp) == pytest.approx(0.875)


def test_adoption_for_month_with_single_ramp_point_holds_flat_before_and_after():
    ramp = {6: 0.60}
    # Before the single point (but after go-live), interpolates from the
    # implicit (0, 0.0) anchor up to (6, 0.60).
    assert adoption_for_month(3, ramp) == pytest.approx(0.30)
    # At and beyond the single point, holds flat.
    assert adoption_for_month(6, ramp) == pytest.approx(0.60)
    assert adoption_for_month(100, ramp) == pytest.approx(0.60)


def test_adoption_for_month_zero_ramp_speed_never_advances_past_implicit_zero_anchor():
    ramp = {1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}
    # A degenerate ramp_speed of 0 means effective time is always 0
    # (months_since_golive * 0), which is exactly the implicit (0, 0.0)
    # anchor point the engine prepends -- so adoption never leaves 0%,
    # no matter how far past go-live the real calendar month is.
    assert adoption_for_month(24, ramp, ramp_speed=0.0) == pytest.approx(0.0)
    assert adoption_for_month(1, ramp, ramp_speed=0.0) == pytest.approx(0.0)


def test_adoption_for_month_explicit_zero_anchor_is_not_duplicated():
    # Ramp schedules that already define month 0 explicitly should not get
    # a second (0, 0.0) anchor prepended ahead of it.
    ramp = {0: 0.05, 4: 0.40}
    assert adoption_for_month(2, ramp) == pytest.approx(0.225)  # halfway 0.05 -> 0.40


# ---------------------------------------------------------------------------
# Seeded data: exactly 24 use cases across at least 6 business functions,
# each one a valid, schema-complete input to the engine.
# ---------------------------------------------------------------------------

def test_sample_use_cases_file_has_exactly_24_entries():
    cases = load_sample_use_cases()
    assert len(cases) == 24


def test_sample_use_cases_span_at_least_six_business_functions():
    cases = load_sample_use_cases()
    functions = {c["business_function"] for c in cases}
    assert len(functions) >= 6


def test_sample_use_cases_have_unique_names():
    cases = load_sample_use_cases()
    names = [c["use_case_name"] for c in cases]
    assert len(names) == len(set(names))


def test_sample_use_cases_all_have_required_schema_fields():
    cases = load_sample_use_cases()
    for case in cases:
        missing = REQUIRED_USE_CASE_FIELDS - set(case.keys())
        assert not missing, f"{case.get('use_case_name', '?')} missing fields: {missing}"
        assert isinstance(case["roles_affected"], list) and case["roles_affected"]
        assert 0.0 <= case["savings_pct_per_unit"] <= 1.0
        assert case["baseline_hours_per_unit"] > 0
        assert case["monthly_volume"] >= 0
        assert case["labor_cost_per_hour"] >= 0
        assert case["one_time_implementation_cost"] >= 0
        assert case["ongoing_monthly_tech_cost"] >= 0
        assert case["timeline_months_to_go_live"] >= 0
        assert all(0.0 <= p <= 1.0 for p in case["ramp_schedule"].values())


def test_sample_use_cases_each_build_a_valid_three_scenario_business_case():
    cases = load_sample_use_cases()
    for case in cases:
        inputs = use_case_to_inputs(case)
        result = build_business_case(inputs)
        assert {s.name for s in result.scenarios} == {"conservative", "expected", "upside"}
        by_name = {s.name: s for s in result.scenarios}
        # Conservative should never out-earn expected, expected never out-earn upside.
        assert by_name["conservative"].total_savings_3yr <= by_name["expected"].total_savings_3yr
        assert by_name["expected"].total_savings_3yr <= by_name["upside"].total_savings_3yr
