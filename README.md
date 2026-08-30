# AI Value Engineering Agent

**Turns a proposed AI use case into an auditable payback/ROI/NPV business case in minutes, with every number traceable to a formula, not a model.**

## What this demonstrates

- Translating a proposed AI use case into the language a CFO or business sponsor actually needs to approve budget: payback period, 3-year ROI, NPV, and sensitivity ranges.
- A "trust but verify" pattern for AI-adjacent tooling — the calculation engine is 100% deterministic and unit-tested; the LLM (when enabled) is confined to narrating numbers it did not generate, never inventing them.
- Structuring adoption-ramp and sensitivity analysis (conservative / expected / aggressive) as one parameterized engine function instead of three divergent spreadsheets, so scenarios stay internally consistent.

## What this demo is / What this demo is not

**Is:**
- A deterministic finance calculation engine (payback, 3-year ROI, NPV, sensitivity scenarios) with an optional LLM narration layer, fully runnable locally with synthetic data.
- A working example of a "trust but verify" pattern: the LLM only narrates numbers the engine already computed, and every formula is unit-tested.

**Is not:**
- Not a system with real authentication or authorization — this is a single-user local demo with no access control of any kind.
- Not connected to any live integration beyond the optional Claude narration call (`src/llm.py`, gated by `MOCK_MODE`) — there is no real CRM, ERP, ticketing, or time-tracking system behind it.
- Not hosted anywhere — there is no deployed URL; it runs locally via the Quickstart commands below.
- Not built on real company data — all presets and figures are synthetic and fictional.

## Demo moment

Pick "Customer support ticket triage" from the preset dropdown (5,000 tickets/month, 0.25 hours baseline triage time, $32/hr fully-loaded cost, 55% expected effort reduction, $60,000 one-time implementation, $3,200/month ongoing tech cost, 3-month timeline to go live) and click **Calculate business case**. The app returns:

- **Payback period:** the month cumulative cash flow turns positive, computed from the adoption ramp — not a guess.
- **3-year ROI** and **3-year NPV** (at an 8% annual discount rate) for the expected case, plus a chart overlaying conservative, expected, and aggressive scenarios.
- A full **assumptions register** table — every input, listed for a finance reviewer to challenge.
- A plain-text **executive summary** paragraph built from those exact numbers (template-based in mock mode; narrated by Claude in live mode, from the same figures).

## Architecture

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

See [`docs/architecture.md`](docs/architecture.md) for the component-by-component description.

## Quickstart

```bash
pip install -r requirements.txt
streamlit run app.py
```

Runs in **mock mode by default** — deterministic calculation and a template-based executive summary, zero API keys required, fully functional out of the box.

## Switching to live mode

```bash
cp .env.example .env
# then edit .env:
#   MOCK_MODE=false
#   ANTHROPIC_API_KEY=sk-ant-...
```

In live mode, `src/llm.py` calls Claude (`claude-sonnet-5`) to write a sharper version of the executive summary — but it is only ever given numbers the engine already computed and is explicitly instructed not to invent or recompute any figure. If the live call fails for any reason, the app falls back to the deterministic template automatically.

## Human review, escalation & exceptions

This tool produces a **planning-level draft business case**, not an approved one. The intended human-in-the-loop points are:

- **Before the case is used for a funding decision**: a finance or FP&A reviewer should validate every row in the assumptions register (labor cost, volume, adoption ramp) against actual data — the engine trusts whatever the form submits.
- **Before adopting the default adoption ramp**: the ramp curve is a reasonable default, not a forecast; the business owner should override it with ramp assumptions specific to their rollout plan.
- **Before circulating the executive summary externally**: in live mode, a human should read the Claude-generated narrative for tone and accuracy before it leaves the tool, even though it cannot alter the underlying numbers.

## Evaluation

"Correct" means: the payback month is the first month cumulative cash flow is non-negative given the stated inputs; 3-year ROI and NPV match their stated formulas exactly; and the conservative/expected/aggressive scenarios are strictly ordered (conservative ROI < expected ROI < aggressive ROI) for any given input set. `tests/test_engine.py` checks all of this against hand-computed values, including a full-adoption/no-ramp case whose monthly savings and payback period are verified by exact arithmetic, and an NPV check against a manually computed discounted cash flow series.

Run the tests:

```bash
pytest
```

## Integration status

| Integration | Status | Notes |
|---|---|---|
| LLM narration (`src/llm.py`) | `mock` by default / `real` when `MOCK_MODE=false` + a valid `ANTHROPIC_API_KEY` | Only ever narrates numbers the engine already computed; falls back to the mock template on any failure. |
| Time-tracking / ticketing system (baseline hours & volume) | `planned` | No live path exists; all inputs are entered manually or loaded from `data/synthetic/sample_use_cases.json`. See Roadmap. |
| Authentication / authorization | not applicable — none implemented | See "Known limitations" below. |

No hosted demo for this prototype — run locally with the Quickstart commands above.

## Known limitations

**Prototype limitations (intentionally out of scope for a demo):**
- No real authentication or authorization — this is a single-user local demo with no access control.
- No database — results live only in Streamlit session state and are lost on refresh/restart.
- No live integration to a real time-tracking, ticketing, or ERP system for baseline hours/volume; inputs are manual or from synthetic presets only.
- No persistence, audit trail of who ran or edited a case, or multi-user support.

**Defects:** none currently known. (`pytest` — 11/11 passing as of this audit; see Evaluation section.)

## Roadmap

- **Prototype** (this repo): single-user Streamlit form, deterministic engine, template or Claude-narrated summary, synthetic presets only.
- **Pilot**: connect to a real time-tracking or ticketing system for baseline hours/volume instead of manual entry; let a small group of business partners submit their own use cases and compare outputs against actuals after go-live.
- **Production controls**: versioned assumption templates by use-case category, mandatory finance sign-off step before a case is marked "approved," audit log of who changed which assumption and when.
- **Rollout & adoption measurement**: track actual adoption-ramp percentage and realized savings against the modeled ramp monthly, and feed the variance back into refining default ramp curves for future business cases.

## Disclaimer

All data in this repository is synthetic and fictional; no real company, client, or person is represented. Outputs are planning-level estimates for internal decision support only — not financial, accounting, tax, or investment advice, and not a substitute for review by qualified finance professionals.

## License

MIT — see [LICENSE](LICENSE).
