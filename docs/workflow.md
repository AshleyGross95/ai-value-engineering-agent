# Workflow

The step-by-step flow a user actually follows in `app.py`, top to bottom.

1. **Open the app.** The title, the **"Public portfolio prototype · Synthetic
   data"** line, a one-paragraph description, and the mock/live mode caption
   render immediately — no login, no setup.

2. **Read the 3-metric panel.** Three `st.metric` tiles show, left to right:
   seeded use-case count (`len()` of `data/synthetic/sample_use_cases.json`,
   currently 24), value-scenario count (`len(SCENARIO_DEFINITIONS)` in
   `src/engine.py`, always 3: conservative / expected / upside), and the
   automated test count (`TEST_COUNT` constant in `app.py`, hand-verified
   against `pytest -v` output).

3. **Choose a starting point.**
   - Pick a sample from the **"Load a sample use case"** dropdown — labeled
     `"<business function> · <use case name>"` — to prefill every form field
     from one of the 24 seeded presets (`on_preset_change` →
     `apply_preset`), or
   - leave it on **"Manual entry"** and fill in the form from scratch.

4. **Click "Reset demo data" at any point** to discard edits: if a preset is
   selected, its fields snap back to that preset's original seeded values;
   in manual entry, the form clears back to its blank defaults. Either way
   any previously calculated result is cleared too, so the screen never
   shows a result that no longer matches the visible inputs.

5. **Fill in / adjust the form** (`st.form("business_case_form")`):
   - Use case identity: name, description, roles affected.
   - Operational inputs: baseline hours per unit, monthly volume, labor
     cost/hour, expected time savings %.
   - Cost & timeline: one-time implementation cost, ongoing monthly tech
     cost, months to go live, annual discount rate.
   - Adoption ramp: % of volume actually using the AI use case at months 1,
     3, 6, and 12 post go-live.

6. **Click "Calculate business case."** This is a Streamlit form, so nothing
   recalculates on every keystroke — inputs are validated and the engine
   runs once per submit (`validate_inputs()` → `build_inputs_from_form()` →
   `build_business_case()`). Submitting again with different values always
   re-runs the full calculation and replaces the prior result, so the
   numbers on screen are guaranteed to match the last-submitted inputs.

7. **Validation errors, if any**, render as `st.error()` messages above the
   form and no result is computed or shown until they're fixed (e.g.
   negative costs, an empty use-case name, a ramp point outside 0–100%).

8. **Read the results**, all computed by `src/engine.py` from the exact
   submitted inputs:
   - Metrics row: payback period, 3-year ROI, 3-year NPV for the **expected**
     scenario.
   - Cumulative cash-flow chart overlaying conservative / expected / upside.
   - Assumptions register: every input, in a table, for a reviewer to
     challenge line by line.
   - Executive summary, explicitly labeled **"Draft for human review"** —
     a template-based paragraph in mock mode, or a Claude-narrated paragraph
     in live mode (narrating the same already-computed numbers either way).

9. **Change the mind, adjust an input, resubmit.** Because everything lives
   in `st.session_state` and the engine is a pure function of the submitted
   inputs, changing any field and clicking "Calculate business case" again
   visibly updates every downstream number, the chart, and the summary.

10. **Reset and try another use case** using "Reset demo data" and a
    different dropdown selection, or start over in manual entry.
