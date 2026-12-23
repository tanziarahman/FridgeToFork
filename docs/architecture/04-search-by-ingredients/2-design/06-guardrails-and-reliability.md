# Guardrails and Reliability

## Data correctness

- Use only the active validated Feature 8 snapshot.
- Trust only canonical ingredient identities and saved role classifications
  returned by Feature 8; Feature 4 does not normalize or classify by guessing.
- Treat `ESSENTIAL` as required and `OPTIONAL` as non-required.
- Keep uncertain role assignments out of confirmed match ranking and label
  them as other possibilities.
- Preserve Feature 8's preference evidence and data-quality status unchanged.
- Never turn unknown, stale, or unavailable data into a no-match or a
  success-shaped empty result.

## User control

- Do not broaden cuisine or relax a strict preference without explicit user
  confirmation.
- Preserve the submitted request when reporting unknown terms or asking for
  confirmation.
- Ingredient search remains local-only; there is no web fallback.

## Runtime behavior

- Reuse Feature 1 authentication, authorization, idempotency, rate limits, and
  Docker runtime.
- Keep catalogue and database work bounded by the existing application
  request-timeout policy.
- Discard responses for superseded search generations.
- Use deterministic matching and ordering. Any final tie-breaker must be stable
  and documented in the shared candidate contract.

Production SLOs and backup/restore requirements are out of scope for the
non-production demo. Privacy, authorization, honest failure states, and
provider-cost controls remain required.
