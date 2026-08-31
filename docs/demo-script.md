# Demo script (60–90 seconds)

Read this verbatim while clicking along in the app. Timings are approximate.

---

**[0:00–0:10] Open the app.**

"This is the AI Value Engineering Agent — it turns a proposed AI use case
into an auditable payback, ROI, and NPV business case. Everything you see is
a public portfolio prototype running on synthetic data — no real company
numbers anywhere. Up top: 24 seeded use cases, 3 value scenarios, and 27
automated tests backing the math — all literal counts, not marketing
numbers."

**[0:10–0:25] Pick a preset.**

"Instead of typing numbers by hand, I'll load a real-shaped example." →
Open the **"Load a sample use case"** dropdown, select
**"Customer Support · Customer support ticket triage."**

"That's 5,000 support tickets a month, a quarter-hour of manual triage each,
a $32/hour fully-loaded agent cost, a 55% expected reduction in triage time,
$60,000 to implement, and $3,200 a month in ongoing tech cost — all typical,
fictional numbers for this kind of use case."

**[0:25–0:35] Calculate.**

Click **"Calculate business case."**

"Nothing here is a language model guessing at an ROI — every number below
comes from plain arithmetic in `src/engine.py`, which is fully unit-tested."

**[0:35–0:55] Walk the results.**

"Payback period, 3-year ROI, and 3-year NPV for the expected case, right at
the top. Below that, a chart overlaying three scenarios — conservative,
expected, and upside — built from the exact same formula with different
savings and adoption-speed multipliers, not three separate spreadsheets that
could drift out of sync."

**[0:55–1:10] Show the assumptions register.**

Scroll to the assumptions table.

"Every single input is listed here — labor cost, volume, the adoption ramp
— because a business case like this should be challengeable line by line by
whoever has to approve the budget, not a black box."

**[1:10–1:25] Show the executive summary and its label.**

Scroll to "Executive summary."

"And here's the write-up — explicitly labeled 'Draft for human review,'
because this tool hands a finance or business reviewer a starting point, not
a final answer. In mock mode this paragraph is template-generated from the
same numbers you just saw; in live mode, Claude narrates those exact numbers
into sharper prose, but it's never allowed to invent or recompute a figure."

**[1:25–1:30] Reset.**

Click **"Reset demo data."**

"And 'Reset demo data' snaps everything back to this preset's original
values if I'd edited anything — so the next person always starts from a
clean, known state."

---

**End of script.**
