# Slice 2 — Tool Registry and Deterministic Dispatch

**Risk:** High — these contracts are travelled by every other feature;
getting shapes/errors wrong creates rework everywhere.

**Depends on:** Slice 1 and Gate 1.

## Behavior

A typed submission (Feature 2 form) flows through Feature 1's envelope into
the registry, which validates arguments for the named tool and dispatches to
a fake tool implementation. The typed result — success with canned fixture
data, or a distinct no-match/validation/failure outcome using the shared
taxonomy — renders in the results area. Unknown tools and malformed
arguments are rejected before any dispatch. No model call occurs on this
typed path.

## Files it may touch

Logical boundaries, exact paths frozen at Gate 0:

- Feature 10 registry, argument validators, and dispatch via Feature 1's
  orchestrator/envelope.
- Fake implementations of all nine tools behind their contracts (test/demo
  fixtures only, clearly not catalogue data).
- Shared error-taxonomy mapping from fake outcomes.
- Contract/unit tests asserting dispatch and rejection behaviour.

Real feature adapters arrive in Slice 4; no model, persistence of agent
state, or provider calls here.

## Tests — errors first

1. Unknown tool name and extra/malformed arguments are rejected with zero
   dispatches.
2. Missing/foreign conversation authorization rejects before dispatch.
3. Each taxonomy status from a fake maps to its distinct rendered outcome;
   only `SUCCESS` renders data.
4. Typed submission makes zero model calls (fake call-count assertion).
5. A valid typed dish submission dispatches `find_by_dish` and renders the
   canned fixture outcome.

## Done checklist

- [x] Gate 1 recorded: per-tool argument/result shapes and taxonomy frozen
  (`docs/architecture/10-agent-and-tools/3-decisions/03-implementation-gate-record.md`).
- [x] Envelope fields (auth, conversation, generation) propagated unchanged.
- [x] Fake tools live only behind contracts; no fake data presented as real
  catalogue data outside tests/demo fixtures.
- [x] Focused and full Docker tests pass.
