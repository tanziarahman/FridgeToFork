# Reliability and Scalability

Kept deliberately light: this project will not go into production. No SLOs,
eval platforms, or provider guarantees — just deterministic behaviour and
honest failures.

## Consistency

- One envelope per turn (Feature 1): results bind to preference revision,
  snapshot, and request generation; stale results are discarded.
- Chains are fixed sequences; retries happen only inside the owning tool's
  existing controls (bounded, idempotent where supported), never by the
  model improvising a second path.
- Preference saves complete (atomically, Feature 3) before any rerun
  dispatches with them.

## Failure behavior

| Failure | Required behavior |
|---|---|
| Invalid/ambiguous model intent | Clarification or bounded validation error; no tool dispatch. |
| Unauthorized / foreign conversation | Reject before model or tool access. |
| Tool validation error | Distinct message; no state change, no provider call. |
| Provider failure / unavailable | Distinct retryable state; never narrated as zero results. |
| Legitimate no-match | Shown with its reason; preference relaxation stays user-controlled (Feature 3). |
| Stale revision/generation result | Discarded; prior results marked stale (Feature 3/6 rules). |
| Related-content tool failure | Omit that section; core recipes unaffected. |

## Scalability and cost (demo scale)

- Typed paths skip the model entirely; free-form turns make at most the
  bounded Feature 1 calls (parse once, phrase once).
- External work remains under existing per-request/provider budgets
  (Features 1/5); rapid preference edits coalesce per Feature 3.
- No agent framework, vector store, queue, or extra container is added.

## Operational signals

Log bounded outcome categories (tool, status, reason) without raw chat text,
arguments containing user content, or provider payloads.
