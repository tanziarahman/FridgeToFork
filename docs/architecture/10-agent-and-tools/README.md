# Feature 10: Agent and Tool Responsibilities

Feature 10 is the contract layer between the language model and the
application: which tools exist, what each one accepts and returns, what the
model may and may not decide, and how the two search chains run
deterministically through those tools.

**Status:** Implemented in the modular monolith (backend/service layer) with
Docker tests passing as of 2026-12-24. Fakes remain the default for the
non-production demo. Gate records and guardrail evidence are in
[`3-decisions/03-implementation-gate-record.md`](3-decisions/03-implementation-gate-record.md)
and [`5-results/guardrail-scenario-evidence.md`](5-results/guardrail-scenario-evidence.md).

See [`1-discovery/01-discovery-notes.md`](1-discovery/01-discovery-notes.md),
[`2-design/README.md`](2-design/README.md), and
[`3-decisions/01-planner-decisions.md`](3-decisions/01-planner-decisions.md).
