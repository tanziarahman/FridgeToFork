# Open Decisions Summary

Confirmed product choices are recorded in the
[Feature 3 owner decision register](../3-decisions/01-owner-decisions.md).
The following items still need resolution before the design is final or
implementation begins.

## Product and contract decisions

- Resolve **F3-D17**: Feature 8's authoritative evidence and review criteria
  for verified diet labels.
- **F3-D18 responsibility is resolved:** Feature 8 applies preferences;
  Features 4/5 pass evidence through; Feature 6 displays it. The exact typed
  fields and error/status shape still need to be frozen across the features.
- **F3-D19 fallback behavior is resolved:** a strict-preference miss alone does
  not trigger web fallback. Feature 8's documents must reflect F3-D11.
- Resolve **F3-D20**: Feature 6's presentation of reliable, estimated,
  unknown, and unverified preference evidence.
- **F3-D23 is resolved:** calculated-but-estimated calories do not satisfy a
  strict calorie limit.
- Resolve **F3-D24**: request limits/coalescing for repeated edits and searches,
  coordinated with Features 1, 5, and 8.

## Project/runtime decisions

- Reuse approved Gate 0 runtime through **F3-D22**. UI framework and external
  provider choices remain project-level decisions.
- Resolve **F3-D21**: how conversation preferences follow Feature 1's export,
  deletion, backup, and retention policies.
- Production SLOs are out of scope. Demo request and provider-cost limits remain
  under F3-D24 and the Feature 1/5/8 budget decisions.

## Short open-items list

- Close F3-D17, F3-D20, F3-D21, and F3-D24 in the owner decision register.
- Freeze the exact F3-D18 typed preference/evidence contract across Features
  1/3/4/5/6/8.
- Align Feature 8's fallback and strict-calorie behavior with the resolved
  F3-D19/F3-D23 decisions.
- Resolve Feature 1 lifecycle (F3-D21); Gate 0 runtime is already approved.
- Approve the Feature 3 design and complete its build plan before implementation.

No application code, tests, Docker configuration, dependencies, commits, or
pushes are authorized by this design draft.
