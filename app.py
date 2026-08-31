"""AI Value Engineering Agent — Streamlit front-end.

A transparent ROI/TCO business-case calculator for a proposed AI use case.
This is not a chatbot: every number on screen comes from the deterministic
finance engine in `src/engine.py`. The only place an LLM is ever involved
is narrating those already-computed numbers into an executive summary
paragraph (`src/llm.py`), gated by MOCK_MODE.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import streamlit as st

from src.engine import SCENARIO_DEFINITIONS, build_business_case
from src.llm import generate_executive_summary
from src.models import DEFAULT_RAMP_MONTHS, DEFAULT_RAMP_PCTS, BusinessCaseInputs

APP_DIR = Path(__file__).resolve().parent
SAMPLE_USE_CASES_PATH = APP_DIR / "data" / "synthetic" / "sample_use_cases.json"

DEFAULT_RAMP_PCT_MAP = dict(zip(DEFAULT_RAMP_MONTHS, DEFAULT_RAMP_PCTS))

# Hardcoded because a pytest count can't be computed at import time inside the
# running app. This MUST be updated by hand whenever tests/test_engine.py
# gains or loses tests — it was last verified by running `pytest -v` and
# counting the passed tests in the output.
TEST_COUNT = 27  # keep in sync with tests/test_engine.py; verified via pytest

FIELD_DEFAULTS = {
    "use_case_name": "",
    "description": "",
    "roles_affected_raw": "",
    "baseline_hours_per_unit": 4.0,
    "monthly_volume": 100.0,
    "labor_cost_per_hour": 50.0,
    "one_time_implementation_cost": 40000.0,
    "ongoing_monthly_tech_cost": 1500.0,
    "timeline_months_to_go_live": 2,
    "savings_pct_per_unit": 40.0,
    "discount_rate_annual": 8.0,
    "ramp_m1": DEFAULT_RAMP_PCT_MAP[1] * 100,
    "ramp_m3": DEFAULT_RAMP_PCT_MAP[3] * 100,
    "ramp_m6": DEFAULT_RAMP_PCT_MAP[6] * 100,
    "ramp_m12": DEFAULT_RAMP_PCT_MAP[12] * 100,
}


@st.cache_data
def load_sample_use_cases() -> list[dict]:
    with open(SAMPLE_USE_CASES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def preset_label(preset: dict) -> str:
    """Dropdown label combining business function/industry with the use
    case name, e.g. 'Sales · AI-assisted proposal drafting'."""
    return f"{preset.get('business_function', 'General')} · {preset['use_case_name']}"


def load_presets_by_label() -> dict[str, dict]:
    return {preset_label(p): p for p in load_sample_use_cases()}


def apply_preset(preset: dict) -> None:
    """Push a preset's values into session_state so the form widgets pick
    them up on the next render (called from the preset selectbox callback)."""
    st.session_state["use_case_name"] = preset["use_case_name"]
    st.session_state["description"] = preset["description"]
    st.session_state["roles_affected_raw"] = ", ".join(preset["roles_affected"])
    st.session_state["baseline_hours_per_unit"] = float(preset["baseline_hours_per_unit"])
    st.session_state["monthly_volume"] = float(preset["monthly_volume"])
    st.session_state["labor_cost_per_hour"] = float(preset["labor_cost_per_hour"])
    st.session_state["one_time_implementation_cost"] = float(preset["one_time_implementation_cost"])
    st.session_state["ongoing_monthly_tech_cost"] = float(preset["ongoing_monthly_tech_cost"])
    st.session_state["timeline_months_to_go_live"] = int(preset["timeline_months_to_go_live"])
    st.session_state["savings_pct_per_unit"] = float(preset["savings_pct_per_unit"]) * 100
    st.session_state["discount_rate_annual"] = float(preset.get("discount_rate_annual", 0.08)) * 100
    ramp = preset.get("ramp_schedule", {})
    st.session_state["ramp_m1"] = float(ramp.get("1", DEFAULT_RAMP_PCT_MAP[1])) * 100
    st.session_state["ramp_m3"] = float(ramp.get("3", DEFAULT_RAMP_PCT_MAP[3])) * 100
    st.session_state["ramp_m6"] = float(ramp.get("6", DEFAULT_RAMP_PCT_MAP[6])) * 100
    st.session_state["ramp_m12"] = float(ramp.get("12", DEFAULT_RAMP_PCT_MAP[12])) * 100


def on_preset_change() -> None:
    choice = st.session_state.get("preset_choice")
    if choice and choice != "Manual entry":
        presets_by_label = load_presets_by_label()
        if choice in presets_by_label:
            apply_preset(presets_by_label[choice])


def ensure_defaults() -> None:
    for key, value in FIELD_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_demo_data() -> None:
    """Restore canonical seeded state: if a sample preset is currently
    selected, snap its fields back to that preset's original values
    (discarding any manual edits made after loading it); otherwise reset
    the form to its blank starting defaults. Also clears any previously
    calculated result so the screen matches the restored inputs."""
    choice = st.session_state.get("preset_choice", "Manual entry")
    presets_by_label = load_presets_by_label()
    if choice and choice != "Manual entry" and choice in presets_by_label:
        apply_preset(presets_by_label[choice])
    else:
        st.session_state["preset_choice"] = "Manual entry"
        for key, value in FIELD_DEFAULTS.items():
            st.session_state[key] = value
    st.session_state.pop("result", None)


def validate_inputs() -> list[str]:
    errors = []
    if not st.session_state["use_case_name"].strip():
        errors.append("Use case name / description is required.")
    if st.session_state["baseline_hours_per_unit"] <= 0:
        errors.append("Baseline effort per unit must be greater than 0 hours.")
    if st.session_state["monthly_volume"] < 0:
        errors.append("Monthly volume cannot be negative.")
    if st.session_state["labor_cost_per_hour"] < 0:
        errors.append("Labor cost per hour cannot be negative.")
    if st.session_state["one_time_implementation_cost"] < 0:
        errors.append("One-time implementation cost cannot be negative.")
    if st.session_state["ongoing_monthly_tech_cost"] < 0:
        errors.append("Ongoing monthly tech cost cannot be negative.")
    if st.session_state["timeline_months_to_go_live"] < 0:
        errors.append("Implementation timeline cannot be negative.")
    if not (0 <= st.session_state["savings_pct_per_unit"] <= 100):
        errors.append("Expected time savings must be between 0% and 100%.")
    for label, key in (("month 1", "ramp_m1"), ("month 3", "ramp_m3"), ("month 6", "ramp_m6"), ("month 12", "ramp_m12")):
        if not (0 <= st.session_state[key] <= 100):
            errors.append(f"Adoption ramp at {label} must be between 0% and 100%.")
    return errors


def build_inputs_from_form() -> BusinessCaseInputs:
    roles = [r.strip() for r in st.session_state["roles_affected_raw"].split(",") if r.strip()]
    ramp_schedule = {
        1: st.session_state["ramp_m1"] / 100,
        3: st.session_state["ramp_m3"] / 100,
        6: st.session_state["ramp_m6"] / 100,
        12: st.session_state["ramp_m12"] / 100,
    }
    return BusinessCaseInputs(
        use_case_name=st.session_state["use_case_name"].strip(),
        description=st.session_state["description"].strip(),
        roles_affected=roles,
        baseline_hours_per_unit=st.session_state["baseline_hours_per_unit"],
        monthly_volume=st.session_state["monthly_volume"],
        labor_cost_per_hour=st.session_state["labor_cost_per_hour"],
        one_time_implementation_cost=st.session_state["one_time_implementation_cost"],
        ongoing_monthly_tech_cost=st.session_state["ongoing_monthly_tech_cost"],
        timeline_months_to_go_live=int(st.session_state["timeline_months_to_go_live"]),
        savings_pct_per_unit=st.session_state["savings_pct_per_unit"] / 100,
        ramp_schedule=ramp_schedule,
        discount_rate_annual=st.session_state["discount_rate_annual"] / 100,
    )


def render_chart(result) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    colors = {"conservative": "#c0392b", "expected": "#2c3e50", "upside": "#27ae60"}
    for scenario in result.scenarios:
        months = [r.month for r in scenario.monthly_results]
        cumulative = [r.cumulative_cash_flow for r in scenario.monthly_results]
        ax.plot(months, cumulative, label=scenario.name.capitalize(), color=colors.get(scenario.name), linewidth=2)
    ax.axhline(0, color="gray", linewidth=1, linestyle="--")
    ax.set_xlabel("Month")
    ax.set_ylabel("Cumulative cash flow ($)")
    ax.set_title("Cumulative cash flow by scenario (36-month horizon)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    st.pyplot(fig)


def render_metrics(expected) -> None:
    col1, col2, col3 = st.columns(3)
    payback_display = f"Month {expected.payback_month}" if expected.payback_month is not None else "> 3 years"
    col1.metric("Payback period", payback_display)
    col2.metric("3-year ROI", f"{expected.roi_3yr:.0%}")
    col3.metric("3-year NPV", f"${expected.npv:,.0f}")


def render_assumptions_table(assumptions) -> None:
    st.subheader("Assumptions register")
    st.caption("Every input assumption behind this business case, for audit and review.")
    rows = [{"Assumption": a.label, "Value": a.value, "Category": a.category} for a in assumptions]
    st.table(rows)


def main() -> None:
    st.set_page_config(page_title="AI Value Engineering Agent", layout="wide")
    ensure_defaults()

    mock_mode = os.environ.get("MOCK_MODE", "true").strip().lower() not in ("false", "0", "no")

    st.title("AI Value Engineering Agent")
    st.markdown("**Public portfolio prototype · Synthetic data**")
    st.write(
        "An executive-facing ROI / TCO business-case calculator for a proposed AI use case. "
        "This is a transparent calculation engine, not a chatbot — every figure below is "
        "computed by deterministic finance logic in `src/engine.py`."
    )
    st.caption(
        ("Running in **mock mode** (default) — deterministic logic only, no API key required."
         if mock_mode else
         "Running in **live mode** — the executive summary is narrated by Claude from the numbers the engine computed.")
    )

    presets = load_sample_use_cases()
    m1, m2, m3 = st.columns(3)
    m1.metric("Seeded use cases", len(presets))  # literal len() of data/synthetic/sample_use_cases.json
    m2.metric("Value scenarios", len(SCENARIO_DEFINITIONS))  # literal len() of src/engine.py SCENARIO_DEFINITIONS
    m3.metric("Automated tests", TEST_COUNT)  # hardcoded, verified via pytest — see TEST_COUNT comment above

    preset_names = ["Manual entry"] + [preset_label(p) for p in presets]
    sel_col, reset_col = st.columns([5, 1])
    sel_col.selectbox(
        "Load a sample use case (or fill in the form manually)",
        preset_names,
        key="preset_choice",
        on_change=on_preset_change,
    )
    reset_col.write("")  # vertical spacer to align the button with the selectbox
    reset_col.button("Reset demo data", on_click=reset_demo_data, help="Restore the selected preset's original values (or blank defaults in manual entry), discarding any edits.")

    with st.form("business_case_form"):
        st.subheader("Use case")
        st.text_input("Use case name", key="use_case_name")
        st.text_area("Description", key="description", height=80)
        st.text_input("Roles affected (comma-separated)", key="roles_affected_raw", help="e.g. Proposal writers, Sales engineers")

        st.subheader("Operational inputs")
        c1, c2 = st.columns(2)
        c1.number_input("Baseline effort per unit (hours)", key="baseline_hours_per_unit", min_value=0.0, step=0.25)
        c2.number_input("Monthly volume (units of work / month)", key="monthly_volume", min_value=0.0, step=1.0)
        c1.number_input("Fully-loaded labor cost ($/hour)", key="labor_cost_per_hour", min_value=0.0, step=1.0)
        c2.number_input("Expected time savings per unit (%)", key="savings_pct_per_unit", min_value=0.0, max_value=100.0, step=1.0)

        st.subheader("Cost & timeline")
        c3, c4 = st.columns(2)
        c3.number_input("One-time implementation cost ($)", key="one_time_implementation_cost", min_value=0.0, step=500.0)
        c4.number_input("Ongoing monthly technology/subscription cost ($)", key="ongoing_monthly_tech_cost", min_value=0.0, step=100.0)
        c3.number_input("Implementation timeline (months to go live)", key="timeline_months_to_go_live", min_value=0, step=1)
        c4.number_input("Annual discount rate for NPV (%)", key="discount_rate_annual", min_value=0.0, max_value=50.0, step=0.5)

        st.subheader("Adoption ramp (% of volume using the agent, post go-live)")
        st.caption("Default is a simple ramp curve; override any point as needed.")
        r1, r2, r3, r4 = st.columns(4)
        r1.number_input("Month 1 (%)", key="ramp_m1", min_value=0.0, max_value=100.0, step=5.0)
        r2.number_input("Month 3 (%)", key="ramp_m3", min_value=0.0, max_value=100.0, step=5.0)
        r3.number_input("Month 6 (%)", key="ramp_m6", min_value=0.0, max_value=100.0, step=5.0)
        r4.number_input("Month 12 (%)", key="ramp_m12", min_value=0.0, max_value=100.0, step=5.0)

        submitted = st.form_submit_button("Calculate business case")

    if submitted:
        errors = validate_inputs()
        if errors:
            for e in errors:
                st.error(e)
            st.session_state.pop("result", None)
        else:
            inputs = build_inputs_from_form()
            st.session_state["result"] = build_business_case(inputs)

    result = st.session_state.get("result")
    if result is not None:
        expected = result.expected()
        conservative = next(s for s in result.scenarios if s.name == "conservative")
        upside = next(s for s in result.scenarios if s.name == "upside")

        st.header("Business case results")
        render_metrics(expected)
        render_chart(result)
        render_assumptions_table(result.assumptions)

        st.subheader("Executive summary")
        st.markdown("**Draft for human review** — not a finalized or approved business case.")
        summary = generate_executive_summary(result.inputs, expected, conservative, upside)
        st.write(summary)

    st.divider()
    st.caption(
        "Outputs are planning-level estimates for internal decision support only — "
        "not financial, accounting, or investment advice."
    )


if __name__ == "__main__":
    main()
