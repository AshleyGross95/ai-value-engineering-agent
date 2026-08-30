"""LLM adapter for the AI Value Engineering Agent.

The engine (`src/engine.py`) computes every number in this app. This module
only ever turns already-computed numbers into prose. It never invents,
adjusts, or "improves" a figure — in both mock and live mode, the narrative
must be traceable back to the `ScenarioSummary` / `Assumption` objects it
was handed.

- MOCK_MODE=true (default): a deterministic, template-based narrative is
  generated locally. No network call, no API key required.
- MOCK_MODE=false and ANTHROPIC_API_KEY set: Claude (model `claude-sonnet-5`)
  is asked to write a sharper narrative from the same computed numbers.
  If the live call fails for any reason, we fall back to the mock template
  rather than showing an error, so the demo never breaks.
"""

from __future__ import annotations

import os
from typing import List

from src.models import BusinessCaseInputs, ScenarioSummary


def _is_mock_mode() -> bool:
    return os.environ.get("MOCK_MODE", "true").strip().lower() not in ("false", "0", "no")


def _fmt_money(x: float) -> str:
    return f"${x:,.0f}"


def _fmt_months(m) -> str:
    if m is None:
        return "beyond the 3-year horizon"
    return f"month {m}"


def generate_mock_summary(
    inputs: BusinessCaseInputs,
    expected: ScenarioSummary,
    conservative: ScenarioSummary,
    aggressive: ScenarioSummary,
) -> str:
    """Deterministic, template-based executive summary. Every number below
    is read directly from the engine's output — nothing here is invented."""

    roles = ", ".join(inputs.roles_affected) if inputs.roles_affected else "the affected team"

    return (
        f"{inputs.use_case_name} is a proposed AI use case affecting {roles}, "
        f"expected to reduce effort per unit by {inputs.savings_pct_per_unit:.0%} across "
        f"{inputs.monthly_volume:g} units/month once fully adopted. Under the base ('expected') "
        f"case, this pays back in {_fmt_months(expected.payback_month)}, delivering a 3-year ROI of "
        f"{expected.roi_3yr:.0%} and a net present value of {_fmt_money(expected.npv)} at an "
        f"{inputs.discount_rate_annual:.0%} annual discount rate, against total costs of "
        f"{_fmt_money(expected.total_costs_3yr)} (one-time implementation of "
        f"{_fmt_money(inputs.one_time_implementation_cost)} plus ongoing technology cost). "
        f"Sensitivity is bounded but directional: a conservative case (70% of expected savings, "
        f"slower adoption ramp) still returns {conservative.roi_3yr:.0%} 3-year ROI"
        + (f" with payback in {_fmt_months(conservative.payback_month)}" if conservative.payback_month else " but does not fully pay back within the 3-year horizon")
        + f", while an aggressive case (120% of expected savings, faster ramp) reaches "
        f"{aggressive.roi_3yr:.0%} ROI with payback in {_fmt_months(aggressive.payback_month)}. "
        f"Recommendation: treat this as a planning-level estimate to support a go/no-go decision, "
        f"with the assumptions register below reviewed by finance and the business owner before "
        f"committing budget."
    )


def _build_live_prompt(
    inputs: BusinessCaseInputs,
    expected: ScenarioSummary,
    conservative: ScenarioSummary,
    aggressive: ScenarioSummary,
) -> str:
    return (
        "You are narrating a completed financial business case for an executive audience. "
        "All numbers below were already computed by a deterministic finance engine — "
        "do NOT recompute, adjust, round differently, or invent any number. Use only the "
        "figures given. Write a tight, confident, 4-6 sentence executive summary paragraph "
        "(no headers, no bullet points, no markdown) suitable for a business case memo.\n\n"
        f"Use case: {inputs.use_case_name}\n"
        f"Description: {inputs.description}\n"
        f"Roles affected: {', '.join(inputs.roles_affected)}\n"
        f"Monthly volume: {inputs.monthly_volume:g} units\n"
        f"Baseline effort per unit: {inputs.baseline_hours_per_unit:g} hours\n"
        f"Expected effort reduction: {inputs.savings_pct_per_unit:.0%}\n"
        f"Labor cost: ${inputs.labor_cost_per_hour:,.2f}/hour\n"
        f"One-time implementation cost: ${inputs.one_time_implementation_cost:,.2f}\n"
        f"Ongoing monthly tech cost: ${inputs.ongoing_monthly_tech_cost:,.2f}\n"
        f"Discount rate (annual): {inputs.discount_rate_annual:.1%}\n\n"
        f"Expected case: payback={expected.payback_month}, 3yr ROI={expected.roi_3yr:.1%}, "
        f"NPV=${expected.npv:,.0f}, 3yr total savings=${expected.total_savings_3yr:,.0f}, "
        f"3yr total costs=${expected.total_costs_3yr:,.0f}\n"
        f"Conservative case: payback={conservative.payback_month}, 3yr ROI={conservative.roi_3yr:.1%}\n"
        f"Aggressive case: payback={aggressive.payback_month}, 3yr ROI={aggressive.roi_3yr:.1%}\n"
    )


def generate_executive_summary(
    inputs: BusinessCaseInputs,
    expected: ScenarioSummary,
    conservative: ScenarioSummary,
    aggressive: ScenarioSummary,
) -> str:
    """Public entry point used by app.py. Routes to mock or live narration
    depending on MOCK_MODE / ANTHROPIC_API_KEY, always falling back to the
    deterministic template on any failure."""

    mock_summary = generate_mock_summary(inputs, expected, conservative, aggressive)

    if _is_mock_mode():
        return mock_summary

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return mock_summary

    try:
        import anthropic  # imported lazily so mock mode never needs this dependency

        client = anthropic.Anthropic(api_key=api_key)
        prompt = _build_live_prompt(inputs, expected, conservative, aggressive)
        message = client.messages.create(
            model="claude-sonnet-5",
            max_tokens=500,
            messages=[{"role": "user", "content": prompt}],
        )
        text_parts: List[str] = [
            block.text for block in message.content if getattr(block, "type", None) == "text"
        ]
        live_text = "".join(text_parts).strip()
        return live_text or mock_summary
    except Exception:
        # Never let a live-mode failure break the demo; fall back to the
        # deterministic narrative, which is always available.
        return mock_summary
