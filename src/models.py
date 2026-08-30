"""Domain data models for the AI Value Engineering Agent.

These are plain dataclasses (no ORM, no framework) describing the shape of
a business case: the inputs an executive/analyst supplies, and the outputs
the deterministic engine computes. Keeping these as typed structures makes
`src/engine.py` testable and keeps `app.py` from passing loose dicts around.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


# Default adoption ramp: % of monthly volume actually using the AI use case,
# keyed by month-since-go-live. Values in between are linearly interpolated
# by the engine. This is a sane default the user can override in the form.
DEFAULT_RAMP_MONTHS = (1, 3, 6, 12)
DEFAULT_RAMP_PCTS = (0.20, 0.50, 0.80, 0.95)


@dataclass
class BusinessCaseInputs:
    """Everything the Streamlit form collects for one business case."""

    use_case_name: str
    description: str
    roles_affected: List[str]

    baseline_hours_per_unit: float          # hours of effort per unit today
    monthly_volume: float                   # units of work per month (e.g. proposals/month)
    labor_cost_per_hour: float              # fully-loaded $/hour

    one_time_implementation_cost: float     # $ at month 0
    ongoing_monthly_tech_cost: float        # $/month, starts month 1

    timeline_months_to_go_live: int         # months before adoption can start ramping
    savings_pct_per_unit: float             # expected % reduction in effort per unit (0-1)

    # Ramp: month number -> adoption fraction (0-1) of monthly volume.
    # Keys should include at least month 12; engine interpolates/extends.
    ramp_schedule: dict = field(default_factory=dict)

    horizon_months: int = 36
    discount_rate_annual: float = 0.08

    def __post_init__(self) -> None:
        if not self.ramp_schedule:
            self.ramp_schedule = dict(zip(DEFAULT_RAMP_MONTHS, DEFAULT_RAMP_PCTS))


@dataclass
class MonthlyResult:
    """One row of the month-by-month projection."""

    month: int                 # 0 = implementation month, 1..N = operating months
    adoption_pct: float
    hours_saved: float
    dollar_savings: float
    tech_cost: float
    net_cash_flow: float
    cumulative_cash_flow: float
    discounted_cash_flow: float
    cumulative_discounted_cash_flow: float


@dataclass
class ScenarioSummary:
    """Headline metrics for one scenario (conservative/expected/aggressive)."""

    name: str
    multiplier: float                  # savings multiplier applied vs. expected
    ramp_speed: float                  # >1 = faster ramp, <1 = slower ramp
    monthly_results: List[MonthlyResult]
    payback_month: Optional[int]       # first month cumulative cash flow >= 0
    total_savings_3yr: float
    total_costs_3yr: float
    roi_3yr: float
    npv: float


@dataclass
class Assumption:
    """One row of the auditable assumptions register."""

    label: str
    value: str
    category: str = "input"


@dataclass
class BusinessCaseResult:
    """Full output bundle the app renders: three scenarios + assumptions."""

    inputs: BusinessCaseInputs
    scenarios: List[ScenarioSummary]
    assumptions: List[Assumption]

    def expected(self) -> ScenarioSummary:
        for s in self.scenarios:
            if s.name == "expected":
                return s
        raise ValueError("No 'expected' scenario found")
