# AI Value Engineering Agent

**Maturity:** Live public demo · Synthetic data · Transparent calculations

**Live demo:** https://ai-value-engineering-agent.streamlit.app/ (verified 2026-08-30 — guided flow tested: loaded a seeded preset, submitted, confirmed real computed payback/ROI/NPV output)

## 1. The business problem

Business sponsors proposing an AI use case rarely have a fast, consistent,
challengeable way to answer the question a CFO will actually ask: "what's
the payback, the ROI, and what happens if adoption is slower than hoped?"

## 2. What the agent does

The user completes an AI use-case intake (baseline effort, volume, labor
cost, implementation and ongoing tech cost, timeline, expected savings, and
an adoption ramp). The app runs those inputs through a deterministic
finance engine and produces an editable ROI/TCO scenario model — payback
period, 3-year ROI, 3-year NPV, three sensitivity scenarios, a full
assumptions register, and an executive decision brief — with every number
traceable to a formula, not a model, and explicit guidance on where a human
must review before the case is used to justify budget.

## 3. What this demo is

- A deterministic finance calculation engine (payback, 3-year ROI, NPV,
  three sensitivity scenarios) with an optional LLM narration layer, fully
  runnable locally with synthetic data.
- A working example of a "trust but verify" pattern: the LLM only narrates
  numbers the engine already computed, and every formula is unit-tested.
- Seeded with 24 fictional AI use cases across 8 business functions
  (Sales, Customer Support, Procurement, HR, Finance, Marketing, Legal, IT
  Ops) so a reviewer can see the tool behave sensibly across very different
  cost/volume/labor profiles, not just one cherry-picked example.

## 4. What this demo is not

- Not a system with real authentication or authorization — this is a
  single-user demo with no access control of any kind.
- Not connected to any live integration beyond the optional Claude
  narration call (`src/llm.py`, gated by `MOCK_MODE`) — there is no real
  CRM, ERP, ticketing, or time-tracking system behind it.
- Not built on real company data — all 24 presets and every figure are
  synthetic and fictional; no real company, client, or person is
  represented.
- Not a source of financial, accounting, tax, or investment advice — outputs
  are planning-level estimates for internal decision support only.

## 5. Key workflow

1. Open the app and read the "Public portfolio prototype · Synthetic data"
   banner and the 3-metric panel (seeded use cases / value scenarios /
   automated tests).
2. Load one of 24 sample use cases from the dropdown (labeled by business
   function), or fill in the form manually.
3. Adjust any input — baseline hours, volume, labor cost, implementation and
   ongoing tech cost, timeline, expected savings %, or the adoption ramp —
   and click "Calculate business case."
4. Review the payback/ROI/NPV metrics, the conservative/expected/upside
   scenario chart, the full assumptions register, and the executive summary
   (labeled "Draft for human review").
5. Click "Reset demo data" to discard edits and return to the selected
   preset's original values (or blank defaults in manual entry).

Full walkthrough: [`docs/workflow.md`](docs/workflow.md). Verbatim 60–90
second script: [`docs/demo-script.md`](docs/demo-script.md).

## 6. Demo metrics and how each is calculated

| Metric shown in-app | Value | Exactly how it's calculated |
|---|---|---|
| Seeded use cases | 24 | `len()` of the JSON array in `data/synthetic/sample_use_cases.json`, computed live in `app.py::main` from `load_sample_use_cases()`. |
| Value scenarios | 3 | `len(SCENARIO_DEFINITIONS)` in `src/engine.py` — the tuple defining conservative / expected / upside. |
| Automated tests | 27 | Hardcoded `TEST_COUNT` constant in `app.py` (a running app can't invoke pytest on itself), verified by running `pytest -v` and counting the passed tests — see `docs/evaluation-plan.md`. Must be updated by hand if `tests/test_engine.py` changes; the code comment next to `TEST_COUNT` says so. |
| Payback / 3-yr ROI / 3-yr NPV (per calculated case) | varies by input | `src/engine.py::compute_scenario`, exact formulas documented in that file's module docstring and proven against hand calculations in `tests/test_engine.py`. |

## 7. Architecture overview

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
    F --> J[Executive summary - Draft for human review]
```

Component-by-component description: [`docs/architecture.md`](docs/architecture.md).
Data shapes: [`docs/data-model.md`](docs/data-model.md).

## 8. Integration matrix

| Integration point | Status | Notes |
|---|---|---|
| LLM narration (`src/llm.py`, Claude `claude-sonnet-5`) | `mock` by default / `live` when `MOCK_MODE=false` + valid `ANTHROPIC_API_KEY` | The only integration with a live option. Only ever narrates numbers `src/engine.py` already computed; any failure falls back to the deterministic mock template. |
| Time-tracking / ticketing / HRIS / ERP system (baseline hours & volume) | `planned` | No live path exists; all inputs are entered manually or loaded from `data/synthetic/sample_use_cases.json`. See `docs/production-path.md`. |
| Authentication / authorization | `mock` — not applicable, none implemented | Single-user prototype; see `docs/limitations.md`. |
| Persistence / database | `mock` — session-state only | Results live only in `st.session_state` for the current browser session. |

## 9. Local setup

```bash
git clone <this-repo-url>
cd ai-value-engineering-agent
pip install -r requirements.txt
streamlit run app.py
```

Runs in **mock mode by default** — deterministic calculation and a
template-based executive summary, zero API keys required, fully functional
out of the box.

## 10. Environment variables

See [`.env.example`](.env.example) (copy to `.env` to use):

| Variable | Default | Purpose |
|---|---|---|
| `MOCK_MODE` | `true` | `true`/`false`. When `true` (default), the executive summary is generated by a local deterministic template — no network call, no API key needed. |
| `ANTHROPIC_API_KEY` | *(empty)* | Only read when `MOCK_MODE=false`. Lets `src/llm.py` call Claude to narrate the engine's numbers. Never committed — `.env` is gitignored. |

## 11. Deployment instructions

Target: **Streamlit Community Cloud** (share.streamlit.io).

- Repo: this repository.
- Branch: `main`.
- Main file: `app.py`.
- No secrets required for the default mock-mode deploy.
- For live mode, add `ANTHROPIC_API_KEY` (and optionally `MOCK_MODE=false`)
  in Streamlit Cloud's **Secrets** panel for the app — never commit it to
  the repo.

This pass did not perform any deployment action; see the **NOT VERIFIED**
note below.

## 12. Test and evaluation approach

Full methodology: [`docs/evaluation-plan.md`](docs/evaluation-plan.md).

```bash
pytest -v
```

**27/27 tests passing** as of this release (11 pre-existing + 16 added for
this release pass: scenario-rename regression guards, payback/NPV edge
cases, ramp-interpolation edge cases, and seeded-data schema/build
validation across all 24 use cases).

## 13. Accessibility and privacy notes

- Built entirely from native Streamlit widgets (`st.text_input`,
  `st.number_input`, `st.selectbox`, `st.form_submit_button`, `st.button`),
  which are keyboard-operable and screen-reader-labeled out of the box.
- Streamlit gives limited custom control over focus order or ARIA
  attributes beyond what its native widgets already provide — this app adds
  no custom JavaScript or custom focus management on top of that baseline.
- No PII is collected. The form only accepts business-case assumptions
  (costs, hours, volumes, role names); there is no field for names, emails,
  or any personal identifier, and no data leaves the session except the
  optional live-mode narration prompt sent to Claude, which itself contains
  only the same non-personal business-case figures.

## 14. Known limitations

See [`docs/limitations.md`](docs/limitations.md) for the full list
(no auth, no persistence, no live source-system integration, fixed ramp
checkpoints, best-effort live-mode fallback, and more). No defects are
currently known — 27/27 tests passing.

## 15. Production-readiness roadmap

See [`docs/production-path.md`](docs/production-path.md) for the full
prototype → pilot → production path, including exit criteria for each
stage.

## 16. Screenshot

Deployed and verified live at the URL above. A screenshot/GIF has not been added to this repo yet — NOT VERIFIED as a committed asset; add one from the live deployment when convenient.

---

## Disclaimer

All data in this repository is synthetic and fictional; no real company,
client, or person is represented. Outputs are planning-level estimates for
internal decision support only — not financial, accounting, tax, or
investment advice, and not a substitute for review by qualified finance
professionals.

## License

MIT — see [LICENSE](LICENSE).
