# Open Decisions Summary

Confirmed product choices are recorded in the
[Feature 3 owner decision register](../3-decisions/01-owner-decisions.md).
The following items still need resolution before the design is final or
implementation begins.

## Product and contract decisions

- Resolve **F3-D17**: Feature 8's authoritative evidence and review criteria
  for verified diet labels.
- Resolve **F3-D18**: freeze the Feature 1/3 preference-state contract and
  Feature 3/8 evidence contract, with unchanged propagation through Features
  4/5 to Feature 6.
- Align Feature 8's web-fallback draft with the already-confirmed behavior in
  **F3-D11/F3-D19** before implementation.
- Resolve **F3-D20**: Feature 6's presentation of reliable, estimated,
  unknown, and unverified preference evidence.
- Resolve **F3-D23**: whether a quality-gated calculated estimate may satisfy a
  strict calorie limit, with calculated provenance disclosed.
- Resolve **F3-D24**: request limits/coalescing for repeated edits and searches,
  coordinated with Features 1, 5, and 8.

## Project/runtime decisions

- Select the project language/runtime, application/UI framework, database
  engine, test runner, Docker images, ports, and commands through Feature 1's
  shared runtime gate; see **F3-D22**.
- Resolve **F3-D21**: how conversation preferences follow Feature 1's export,
  deletion, backup, and retention policies.
- Confirm required service-level targets and application request limits with
  the shared project plan.

## Short open-items list

- Close F3-D17–F3-D20 and F3-D23–F3-D24 in the owner decision register.
- Align Feature 8's fallback policy with F3-D11/F3-D19 before implementation.
- Resolve Feature 1 lifecycle and shared runtime gates (F3-D21/F3-D22).
- Approve the Feature 3 design and complete its build plan before implementation.

No application code, tests, Docker configuration, dependencies, commits, or
pushes are authorized by this design draft.
