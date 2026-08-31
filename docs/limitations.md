# Known limitations

Per the prior independent audit, `src/engine.py`'s core logic has no known
defects. The items below are **intentional scope boundaries of a prototype**,
not bugs.

## Prototype limitations (intentionally out of scope for a demo)

- **No real authentication or authorization.** This is a single-user local
  (or single-instance Streamlit Cloud) demo with no access control of any
  kind. Anyone with the URL sees and can edit everything.
- **No database or persistence.** All state — the loaded preset, any edits,
  the last computed result — lives only in `st.session_state` and is lost on
  page refresh, browser close, or app restart.
- **No live integration to a real time-tracking, ticketing, HRIS, ERP, or
  CRM system** for baseline hours, volume, or labor cost. Every input is
  either typed manually or loaded from the 24 synthetic presets in
  `data/synthetic/sample_use_cases.json`.
- **No multi-user support or audit trail.** There is no record of who ran a
  case, what they changed, or when — every session is anonymous and
  independent.
- **No versioning of assumptions.** Editing a loaded preset's fields does not
  create a new named version; "Reset demo data" simply discards the edit and
  returns to the original seeded values (or blank defaults in manual entry).
- **LLM narration is optional and best-effort.** In live mode, if the Claude
  API call fails for any reason (network, auth, rate limit), the app silently
  falls back to the deterministic mock template rather than showing an
  error — this keeps the demo from breaking, but it also means a live-mode
  failure is invisible in the UI beyond the summary reading like the mock
  version.
- **Ramp schedule granularity is fixed at 4 checkpoints** (months 1, 3, 6,
  12) in the form UI, even though `src/engine.py::adoption_for_month` can
  interpolate an arbitrary number of ramp points — a real deployment might
  want more or differently-spaced checkpoints exposed in the UI.
- **Single fixed 36-month horizon and one discount-rate input** in the UI —
  `BusinessCaseInputs.horizon_months` supports any value, but the form does
  not expose changing it away from the 36-month default.

## Defects

None currently known. `pytest -v` — **27/27 passing** as of this release
(see `docs/evaluation-plan.md`). If a defect is found after this release, it
belongs in this section, not silently patched without a note here.
