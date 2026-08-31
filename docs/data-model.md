# Data model

Everything the app reads or writes is described by plain Python dataclasses
in `src/models.py`, plus one static JSON seed file. There is no database and
no ORM — this section documents both.

## `BusinessCaseInputs` (`src/models.py`)

Everything the Streamlit form (or a loaded preset) collects for one business
case.

| Field | Type | Meaning |
|---|---|---|
| `use_case_name` | `str` | Short name of the proposed AI use case. |
| `description` | `str` | Free-text description of what the use case does. |
| `roles_affected` | `List[str]` | Job roles whose work changes. |
| `baseline_hours_per_unit` | `float` | Hours of human effort per unit of work today, before AI. |
| `monthly_volume` | `float` | Units of work per month (e.g. tickets, proposals, invoices). |
| `labor_cost_per_hour` | `float` | Fully-loaded $/hour for the affected role(s). |
| `one_time_implementation_cost` | `float` | $ charged at month 0 only. |
| `ongoing_monthly_tech_cost` | `float` | $/month starting month 1, regardless of adoption. |
| `timeline_months_to_go_live` | `int` | Months before adoption can start ramping up. |
| `savings_pct_per_unit` | `float` | Expected fractional reduction in effort per unit (0–1) once fully adopted. |
| `ramp_schedule` | `dict[int, float]` | Month-since-go-live → adoption fraction (0–1); interpolated/extended by the engine. Defaults to `{1: 0.20, 3: 0.50, 6: 0.80, 12: 0.95}` if empty (see `DEFAULT_RAMP_MONTHS` / `DEFAULT_RAMP_PCTS`). |
| `horizon_months` | `int` | Projection length in months. Default `36`. |
| `discount_rate_annual` | `float` | Annual discount rate used for NPV. Default `0.08`. |

## `MonthlyResult` (`src/models.py`)

One row of the month-by-month projection produced by `compute_scenario`:
`month`, `adoption_pct`, `hours_saved`, `dollar_savings`, `tech_cost`,
`net_cash_flow`, `cumulative_cash_flow`, `discounted_cash_flow`,
`cumulative_discounted_cash_flow`.

## `ScenarioSummary` (`src/models.py`)

Headline metrics for one scenario (`conservative` / `expected` / `upside`):
`name`, `multiplier` (savings multiplier vs. expected), `ramp_speed`,
`monthly_results` (`List[MonthlyResult]`), `payback_month` (`Optional[int]`),
`total_savings_3yr`, `total_costs_3yr`, `roi_3yr`, `npv`.

## `Assumption` (`src/models.py`)

One row of the auditable assumptions register: `label`, `value` (a
human-readable string, not a raw number), `category` (`identity` /
`operational` / `financial` / `methodology`).

## `BusinessCaseResult` (`src/models.py`)

The full output bundle `app.py` renders: `inputs` (the `BusinessCaseInputs`
that produced it), `scenarios` (`List[ScenarioSummary]`, always exactly the
three named above), `assumptions` (`List[Assumption]`). `.expected()` returns
the `expected` scenario by name.

## Seeded data: `data/synthetic/sample_use_cases.json`

A flat JSON array of exactly **24** fictional use-case records, each with the
same shape (a JSON-serializable version of the fields above, plus one extra
label field):

```json
{
  "use_case_name": "AI-assisted proposal drafting",
  "business_function": "Sales",
  "description": "...",
  "roles_affected": ["Proposal writers", "Sales engineers"],
  "baseline_hours_per_unit": 6.0,
  "monthly_volume": 40,
  "labor_cost_per_hour": 65.0,
  "one_time_implementation_cost": 45000.0,
  "ongoing_monthly_tech_cost": 1800.0,
  "timeline_months_to_go_live": 2,
  "savings_pct_per_unit": 0.40,
  "ramp_schedule": {"1": 0.20, "3": 0.50, "6": 0.80, "12": 0.95},
  "discount_rate_annual": 0.08
}
```

- `business_function` is the one field with no counterpart in
  `BusinessCaseInputs` — it is a display-only label (shown in the preset
  dropdown as `"<function> · <use case name>"`) and is never passed into the
  engine.
- `ramp_schedule` keys are JSON strings (`"1"`, `"3"`, …) and are cast to
  `int` before being handed to `BusinessCaseInputs`, matching
  `app.py::apply_preset` and `tests/test_engine.py::use_case_to_inputs`.
- The 24 records span 8 business functions (Sales, Customer Support,
  Procurement, HR, Finance, Marketing, Legal, IT Ops), 3 use cases each —
  see `tests/test_engine.py::test_sample_use_cases_span_at_least_six_business_functions`
  for the enforced minimum (6) and
  `test_sample_use_cases_all_have_required_schema_fields` for the enforced
  shape.
- All figures are fictional and synthetic; no real company, vendor, or
  employee is represented.
