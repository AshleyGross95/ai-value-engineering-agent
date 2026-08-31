# Evaluation plan

This agent has no model in the loop for its numbers — `src/engine.py` is
pure arithmetic. "Correct" therefore means the arithmetic matches its own
stated formulas exactly, for every input the app allows, including edge
cases. This document states what "correct" means and which test proves it.

## What "correct" means

1. **Monthly hours/dollar savings** — for any month after go-live,
   `hours_saved = monthly_volume * baseline_hours_per_unit * adoption_pct *
   effective_savings_pct` and `dollar_savings = hours_saved *
   labor_cost_per_hour`. Before go-live, both are exactly 0 and net cash
   flow is exactly `-ongoing_monthly_tech_cost`.
   - Proven by: `test_full_adoption_no_ramp_monthly_savings_matches_hand_calculation`,
     `test_monthly_net_cash_flow_before_golive_is_just_negative_tech_cost`.

2. **Payback month** — the first month where cumulative (undiscounted) cash
   flow is `>= 0`, or `None` if it never recovers within the horizon.
   - Proven by: `test_payback_period_matches_hand_calculation` (hand-computed
     via `ceil(cost / monthly_net_cash_flow)`),
     `test_payback_month_is_none_when_savings_never_recover_implementation_cost`.

3. **3-year ROI** — `(total_savings - total_costs) / total_costs` over the
   horizon, defined as exactly `0.0` (not a division error) when total costs
   are `0`.
   - Proven by: `test_roi_3yr_is_zero_not_a_division_error_when_total_costs_are_zero`,
     and indirectly by every ordering test below.

4. **NPV** — sum of each month's net cash flow discounted at the monthly
   rate implied by the annual discount rate
   (`(1 + annual)^(1/12) - 1`), including the one-time cost at month 0
   undiscounted (month 0 divisor is `(1+rate)^0 = 1`).
   - Proven by: `test_npv_formula_matches_manual_computation` (compared
     against an independently hand-written discounted sum),
     `test_npv_of_zero_cost_zero_savings_is_zero`,
     `test_horizon_of_zero_months_produces_only_the_implementation_month`.

5. **Scenario ordering** — for any input set, `conservative.roi_3yr <=
   expected.roi_3yr <= upside.roi_3yr` (strict `<` whenever savings are
   nonzero), and cost totals are identical across all three scenarios
   because costs don't scale with the savings multiplier.
   - Proven by: `test_sensitivity_scenarios_are_ordered_conservative_lt_expected_lt_upside`,
     `test_scenarios_share_one_implementation_only_parameters_differ`,
     `test_compute_scenario_month_zero_is_always_negative_implementation_cost_for_every_scenario`,
     and (across all 24 seeded use cases) `test_sample_use_cases_each_build_a_valid_three_scenario_business_case`.

6. **Exactly 3 scenarios, named conservative/expected/upside** — not
   "aggressive" (renamed for the public release), and not any other count.
   - Proven by: `test_scenario_definitions_are_exactly_three_named_conservative_expected_upside`,
     `test_assumptions_register_sensitivity_row_uses_upside_label_not_aggressive`,
     `test_build_business_case_returns_three_scenarios_and_assumptions`.

7. **Adoption ramp interpolation** — linear between defined points, 0 before
   go-live, flat at the last defined value beyond the last point, and a
   `ramp_speed` multiplier correctly compresses/stretches the effective
   timeline (including degenerate ramp speeds).
   - Proven by: `test_adoption_ramp_interpolates_linearly_between_points`,
     `test_ramp_speed_multiplier_accelerates_and_decelerates_adoption`,
     `test_adoption_for_month_exact_boundary_points_return_defined_values_not_interpolated`,
     `test_adoption_for_month_interpolates_between_later_ramp_points`,
     `test_adoption_for_month_with_single_ramp_point_holds_flat_before_and_after`,
     `test_adoption_for_month_zero_ramp_speed_never_advances_past_implicit_zero_anchor`,
     `test_adoption_for_month_explicit_zero_anchor_is_not_duplicated`.

8. **Assumptions register completeness** — every input the engine used is
   present in the register as a human-readable string, not a raw float.
   - Proven by: `test_assumptions_register_captures_every_input`.

9. **Seeded-data integrity** — exactly 24 use cases, spanning at least 6
   business functions, each schema-complete and each capable of producing a
   valid 3-scenario business case with no exception.
   - Proven by: `test_sample_use_cases_file_has_exactly_24_entries`,
     `test_sample_use_cases_span_at_least_six_business_functions`,
     `test_sample_use_cases_have_unique_names`,
     `test_sample_use_cases_all_have_required_schema_fields`,
     `test_sample_use_cases_each_build_a_valid_three_scenario_business_case`.

## What this does not evaluate

- **Narrative quality of the executive summary.** Both the mock template and
  the live Claude narration are prose; there is no automated "is this a good
  paragraph" check. The human-review step described in the README's
  "Human review, escalation & exceptions" section exists precisely because
  no test can substitute for a person reading it.
- **Whether the assumptions themselves are realistic** for any given real
  use case — the engine trusts whatever the form submits; a finance
  reviewer validating inputs against real data is a human step, not a test.

## Running the tests

```bash
pytest -v
```

As of this release: **27/27 passing** (11 pre-existing + 16 new for this
release pass — scenario-rename regression guards, payback/NPV edge cases,
ramp-interpolation edge cases, and full seeded-data schema/build validation
across all 24 use cases). See `tests/test_engine.py` for the full list.
