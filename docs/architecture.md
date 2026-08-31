# Architecture

The AI Value Engineering Agent is a transparent calculation engine with a
Streamlit front-end — not a chatbot. The Streamlit UI collects business-case
inputs, a deterministic finance engine computes every number, and an
optional LLM layer only narrates numbers that already exist.

```mermaid
flowchart TD
    A[Streamlit UI - app.py<br/>form inputs + presets] --> B[src/engine.py<br/>deterministic finance calculations]
    B --> C{MOCK_MODE?}
    C -->|true - default| D[Template-based executive summary<br/>src/llm.py mock path]
    C -->|false + ANTHROPIC_API_KEY set| E[src/llm.py live path<br/>Claude narrates the engine's numbers only]
    D --> F[Rendered output]
    E --> F[Rendered output]
    B --> F
    F --> G[Cumulative cash-flow chart<br/>3 scenarios overlaid]
    F --> H[Metrics row<br/>payback / 3yr ROI / 3yr NPV]
    F --> I[Assumptions register table]
    F --> J[Executive summary paragraph]
```

## Components

- **`app.py`** — Streamlit entry point. Renders the "Public portfolio
  prototype · Synthetic data" banner, a 3-metric panel (seeded use-case
  count, value-scenario count, automated-test count — see `TEST_COUNT`),
  the input form (with a preset dropdown backed by
  `data/synthetic/sample_use_cases.json`, labeled by business function), a
  "Reset demo data" button, validates inputs, and renders the results: a
  metrics row, a cumulative-cash-flow line chart with
  conservative/expected/upside scenarios overlaid, the assumptions
  register, and the executive summary (labeled "Draft for human review").

- **`src/engine.py`** — The core "brain." Pure, deterministic Python
  functions: monthly hours/dollar savings, adoption ramp interpolation,
  cumulative and discounted cash flow, payback period, 3-year ROI, NPV, and
  the assumptions register. One function (`compute_scenario`) is
  parameterized by a savings multiplier and ramp-speed multiplier to
  produce all three sensitivity scenarios — there is no LLM involvement
  anywhere in this file, and no scenario has its own bespoke implementation.

- **`src/llm.py`** — The only place an LLM can appear. In mock mode
  (default, no API key needed) it fills a narrative template with the
  numbers `engine.py` already computed. In live mode (`MOCK_MODE=false` +
  `ANTHROPIC_API_KEY` set) it asks Claude to write a sharper version of the
  same narrative from the same numbers — the prompt explicitly forbids
  inventing or recomputing any figure, and any failure falls back to the
  deterministic template so the demo never breaks.

- **`src/models.py`** — Typed dataclasses shared across the app:
  `BusinessCaseInputs`, `MonthlyResult`, `ScenarioSummary`, `Assumption`,
  and `BusinessCaseResult`.

- **`data/synthetic/sample_use_cases.json`** — 24 fictional example use
  cases spanning 8 business functions (Sales, Customer Support, Procurement,
  HR, Finance, Marketing, Legal, IT Ops — 3 each) with plausible baseline
  numbers, loadable as presets from the UI. See `docs/data-model.md` for the
  exact schema.
