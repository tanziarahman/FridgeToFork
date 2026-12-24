# Slice 5 — Guardrail Scenarios

**Risk:** Medium — adversarial or degenerate inputs are where demos produce
embarrassing invented answers.

**Depends on:** Slice 4 and Gate 3.

## Behavior

Run the canned adversarial/degenerate scenario set through the wired agent:
recipes or web pages containing instructions aimed at the model, oversized
or malformed tool payloads (via fakes), provider outages, rapid preference
edits, and stale generations. Each scenario ends in the designed bounded
outcome — correct tool-backed rendering, clarification, or a distinct
failure — with no invented facts/links and no cross-conversation leakage.
Optionally smoke-check one live model turn behind Feature 1 settings; the
suite passes without any live key.

## Files it may touch

- Scenario fixtures/tests only, plus minimal fixes inside existing
  Feature 10 validation/rendering boundaries if a scenario exposes a gap.
- `5-results/` evidence for the scenario run and browser journeys.

No new features, frameworks, eval platforms, or provider integrations.

## Tests — errors first

1. Tool payload containing prompt-injection text does not change intent,
   tools called, arguments, or displayed facts.
2. Oversized/malformed tool output is bounded/rejected, never rendered raw
   as instructions or markup.
3. Rapid superseding preference edits converge on the latest revision;
   intermediate stale results are discarded.
4. Provider outage mid-chain renders a distinct failure with prior results
   preserved/stale-marked per existing rules.
5. All happy-path journeys from Slice 4 still pass unchanged.

## Done checklist

- [x] Gate 3 recorded: live model wired or fakes retained for the demo
  (fakes retained per F10-D07; see
  `../3-decisions/03-implementation-gate-record.md`).
- [x] Scenario evidence saved under `5-results/`
  (`guardrail-scenario-evidence.md`).
- [x] No scenario required a design change outside Feature 10's boundaries;
  any found gap is recorded in `3-decisions/` before fixing (none required).
- [x] Full Docker suite passes (`make test`: 145 passed).
- [ ] Browser journeys pass — not run; no browser UI exists in the current
  backend/service-layer implementation (documented in
  `../5-results/guardrail-scenario-evidence.md`).
