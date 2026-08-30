"""Deterministic ROI / TCO calculation engine.

This module is the "brain" of the AI Value Engineering Agent. Every number
it produces comes from plain arithmetic on the inputs the user supplies —
there is no LLM call anywhere in this file, and nothing here is
non-deterministic. `src/llm.py` is only ever allowed to *narrate* the
numbers this module computes; it must never invent or alter them.

Core formulas (see README / docs/architecture.md for narrative context):

  monthly hours saved   = monthly_volume * baseline_hours_per_unit
                           * adoption_pct * savings_pct
  monthly $ savings     = hours saved * labor_cost_per_hour
  monthly net cash flow = $ savings - ongoing_monthly_tech_cost
                           (before go-live: just -tech cost, no savings)
  cumulative cash flow  = running sum of net cash flow, with the one-time
                           implementation cost applied at month 0
  payback month         = first month where cumulative cash flow >= 0
  3yr ROI               = (total savings - total costs) / total costs
  NPV                   = sum of net cash flow discounted at a monthly rate
                           derived from the annual discount rate

Sensitivity scenarios (conservative / expected / aggressive) are all
produced by ONE function, `compute_scenario`, parameterized by a savings
multiplier and a ramp-speed multiplier — there are not three copies of
this logic.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from src.models import (
    Assumption,
    BusinessCaseInputs,
    BusinessCaseResult,
    MonthlyResult,
    ScenarioSummary,
)

# Scenario definitions: (name, savings_multiplier, ramp_speed_multiplier)
# - conservative: 70% of expected savings, ramp takes longer to reach target
# - expected:     numbers exactly as entered by the user
# - aggressive:   120% of expected savings, ramp reaches target faster
SCENARIO_DEFINITIONS: Tuple[Tuple[str, float, float], ...] = (
    ("conservative", 0.70, 0.70),
    ("expected", 1.00, 1.00),
    ("aggressive", 1.20, 1.30),
)


def _normalized_ramp_points(ramp_schedule: Dict[int, float]) -> List[Tuple[float, float]]:
    """Return ramp schedule as a sorted list of (month, pct) points, with an
    implicit (0, 0.0) anchor prepended if not already present."""
    points = sorted((float(m), float(p)) for m, p in ramp_schedule.items())
    if not points or points[0][0] != 0.0:
        points = [(0.0, 0.0)] + points
    return points


def adoption_for_month(
    months_since_golive: float,
    ramp_schedule: Dict[int, float],
    ramp_speed: float = 1.0,
) -> float:
    """Adoption fraction (0-1) at a given number of months since go-live.

    Linearly interpolates between the points in `ramp_schedule`. Before
    go-live (months_since_golive <= 0) adoption is 0. After the last defined
    ramp point, adoption holds flat at that last value. `ramp_speed` scales
    time: >1 reaches the same targets sooner (faster ramp), <1 later.
    """
    if months_since_golive <= 0:
        return 0.0

    effective_month = months_since_golive * ramp_speed
    points = _normalized_ramp_points(ramp_schedule)

    if effective_month <= points[0][0]:
        return points[0][1]

    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if effective_month <= x1:
            if x1 == x0:
                return y1
            frac = (effective_month - x0) / (x1 - x0)
            return y0 + frac * (y1 - y0)

    return points[-1][1]  # flat after the last defined ramp point


def monthly_discount_rate(discount_rate_annual: float) -> float:
    """Convert an annual discount rate to an equivalent monthly rate
    (compounding), e.g. 8% annual -> ~0.643% monthly."""
    return (1.0 + discount_rate_annual) ** (1.0 / 12.0) - 1.0


def compute_scenario(
    inputs: BusinessCaseInputs,
    name: str,
    savings_multiplier: float = 1.0,
    ramp_speed: float = 1.0,
) -> ScenarioSummary:
    """Run the full month-by-month projection for one scenario.

    This single function backs conservative / expected / aggressive alike —
    only `savings_multiplier` and `ramp_speed` differ between them.
    """
    horizon = inputs.horizon_months
    monthly_rate = monthly_discount_rate(inputs.discount_rate_annual)
    effective_savings_pct = inputs.savings_pct_per_unit * savings_multiplier

    results: List[MonthlyResult] = []
    cumulative = 0.0
    cumulative_discounted = 0.0
    payback_month: Optional[int] = None

    for month in range(0, horizon + 1):
        if month == 0:
            # Month 0: one-time implementation cost only.
            adoption_pct = 0.0
            hours_saved = 0.0
            dollar_savings = 0.0
            tech_cost = 0.0
            net_cash_flow = -inputs.one_time_implementation_cost
        else:
            months_since_golive = month - inputs.timeline_months_to_go_live
            tech_cost = inputs.ongoing_monthly_tech_cost

            if months_since_golive <= 0:
                # Before go-live: paying for tech/implementation, no savings yet.
                adoption_pct = 0.0
                hours_saved = 0.0
                dollar_savings = 0.0
                net_cash_flow = -tech_cost
            else:
                adoption_pct = adoption_for_month(
                    months_since_golive, inputs.ramp_schedule, ramp_speed
                )
                hours_saved = (
                    inputs.monthly_volume
                    * inputs.baseline_hours_per_unit
                    * adoption_pct
                    * effective_savings_pct
                )
                dollar_savings = hours_saved * inputs.labor_cost_per_hour
                net_cash_flow = dollar_savings - tech_cost

        cumulative += net_cash_flow
        discounted_cf = net_cash_flow / ((1.0 + monthly_rate) ** month)
        cumulative_discounted += discounted_cf

        if payback_month is None and cumulative >= 0:
            payback_month = month

        results.append(
            MonthlyResult(
                month=month,
                adoption_pct=adoption_pct,
                hours_saved=hours_saved,
                dollar_savings=dollar_savings,
                tech_cost=tech_cost,
                net_cash_flow=net_cash_flow,
                cumulative_cash_flow=cumulative,
                discounted_cash_flow=discounted_cf,
                cumulative_discounted_cash_flow=cumulative_discounted,
            )
        )

    total_savings = sum(r.dollar_savings for r in results)
    total_tech_cost = sum(r.tech_cost for r in results)
    total_costs = inputs.one_time_implementation_cost + total_tech_cost
    roi_3yr = (total_savings - total_costs) / total_costs if total_costs else 0.0
    npv = cumulative_discounted

    return ScenarioSummary(
        name=name,
        multiplier=savings_multiplier,
        ramp_speed=ramp_speed,
        monthly_results=results,
        payback_month=payback_month,
        total_savings_3yr=total_savings,
        total_costs_3yr=total_costs,
        roi_3yr=roi_3yr,
        npv=npv,
    )


def compute_all_scenarios(inputs: BusinessCaseInputs) -> List[ScenarioSummary]:
    """Run conservative / expected / aggressive scenarios through the same
    `compute_scenario` function, parameterized differently."""
    return [
        compute_scenario(inputs, name, multiplier, ramp_speed)
        for name, multiplier, ramp_speed in SCENARIO_DEFINITIONS
    ]


def build_assumptions_register(inputs: BusinessCaseInputs) -> List[Assumption]:
    """Produce an auditable list of every input assumption and its value."""
    ramp_str = ", ".join(
        f"month {m}: {p:.0%}" for m, p in sorted(inputs.ramp_schedule.items())
    )
    return [
        Assumption("Use case", inputs.use_case_name, "identity"),
        Assumption("Description", inputs.description or "(none provided)", "identity"),
        Assumption("Roles affected", ", ".join(inputs.roles_affected) or "(none specified)", "identity"),
        Assumption("Baseline effort per unit (hours)", f"{inputs.baseline_hours_per_unit:g}", "operational"),
        Assumption("Monthly volume (units)", f"{inputs.monthly_volume:g}", "operational"),
        Assumption("Fully-loaded labor cost ($/hour)", f"${inputs.labor_cost_per_hour:,.2f}", "financial"),
        Assumption("One-time implementation cost ($)", f"${inputs.one_time_implementation_cost:,.2f}", "financial"),
        Assumption("Ongoing monthly tech/subscription cost ($)", f"${inputs.ongoing_monthly_tech_cost:,.2f}", "financial"),
        Assumption("Implementation timeline (months to go live)", f"{inputs.timeline_months_to_go_live:g}", "operational"),
        Assumption("Expected time savings per unit", f"{inputs.savings_pct_per_unit:.0%}", "operational"),
        Assumption("Adoption ramp (post go-live)", ramp_str, "operational"),
        Assumption("Projection horizon (months)", f"{inputs.horizon_months:g}", "financial"),
        Assumption("Annual discount rate (for NPV)", f"{inputs.discount_rate_annual:.1%}", "financial"),
        Assumption("Sensitivity scenarios", "Conservative 70% savings/slower ramp, Expected as-entered, Aggressive 120% savings/faster ramp", "methodology"),
    ]


def build_business_case(inputs: BusinessCaseInputs) -> BusinessCaseResult:
    """Top-level entry point: run all scenarios and assemble the full result."""
    scenarios = compute_all_scenarios(inputs)
    assumptions = build_assumptions_register(inputs)
    return BusinessCaseResult(inputs=inputs, scenarios=scenarios, assumptions=assumptions)
