# Production path: prototype → pilot → production

This expands the README's Roadmap section with concrete gates between each
stage. Nothing below is implemented in this repo — it states what would need
to be true before moving to the next stage.

## Stage 1 — Prototype (this repo, today)

- Single-user Streamlit app, no login, session-state only.
- Deterministic finance engine (`src/engine.py`), unit-tested (27/27
  passing).
- 24 synthetic use-case presets across 8 business functions, editable
  in-form.
- Optional LLM narration of already-computed numbers, gated by `MOCK_MODE`,
  with automatic fallback to a deterministic template.
- No real data, no persistence, no access control — see
  `docs/limitations.md`.

**Exit criteria to Pilot:** a real business sponsor wants to run their own
use case through this tool and compare the modeled numbers to what actually
happens after go-live.

## Stage 2 — Pilot

- **Real input sourcing**: connect `baseline_hours_per_unit` and
  `monthly_volume` to an actual time-tracking, ticketing, or workflow system
  for at least one real use case, instead of manual entry — while keeping
  the calculation engine untouched (it should not need to change; only the
  input source does).
- **A small group of named business partners** (not anonymous sessions)
  submit their own use cases and get a saved (not just session-state) case
  they can revisit.
- **Realized-vs-modeled tracking**: after each pilot use case goes live,
  capture actual adoption % and actual $ savings at 1/3/6/12 months and
  compare against the modeled ramp and savings — this is the first point at
  which the tool's assumptions get validated against reality rather than
  just internal consistency.
- **Basic persistence**: a lightweight database (even SQLite) so a case
  survives a refresh and can be reopened, replacing pure `st.session_state`.
- **Still single-tenant, still no formal access control** — pilot users are
  trusted by invitation, not authenticated via SSO.

**Exit criteria to Production:** at least one pilot case's realized savings
land within an agreed tolerance of the modeled "expected" scenario, and a
finance stakeholder is willing to sign off on the tool's numbers as an input
to an actual budget decision.

## Stage 3 — Production controls

- **Mandatory finance sign-off step**: a case cannot be marked "approved" for
  budget purposes without an explicit reviewer action recorded against it —
  the assumptions register becomes the artifact a reviewer checks off
  against, not just a display table.
- **Versioned assumption templates by use-case category** (e.g., a
  "customer support automation" template with pre-validated ranges for
  baseline hours and savings %, informed by pilot data) so new cases start
  from calibrated defaults rather than a blank form.
- **Audit log**: who created/edited/approved which assumption and when,
  replacing the current no-audit-trail state.
- **Real authentication and role-based access** (submitter / reviewer /
  approver), replacing the current no-auth state.
- **Multi-tenant support** if this is offered to more than one internal
  business unit or external customer.

## Stage 4 — Rollout & adoption measurement (ongoing, post-production)

- Track actual adoption-ramp percentage and realized savings against the
  modeled ramp on a recurring cadence (not just once at case close), and
  feed the variance back into refining the default ramp curves and
  category-template assumptions used for future business cases.
- Periodically re-validate the discount rate and labor-cost assumptions
  against current finance guidance rather than the values entered at case
  creation time.
