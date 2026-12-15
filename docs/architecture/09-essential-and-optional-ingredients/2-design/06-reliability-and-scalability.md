# Reliability and Scalability

Kept deliberately light: this project will not go into production. No SLOs,
alerts, or backup design — just resumable, idempotent batch behaviour.

## Consistency

- One run per (snapshot version, classifier version); re-running skips
  already-approved labels and resumes the remainder.
- Writes are per-recipe: a recipe's labels land together or not at all, so a
  crash mid-batch never leaves a half-labelled recipe marked approved.
- Cache reuse writes new snapshot-bound rows referencing the original run;
  old snapshots keep their own rows untouched.

## Failure behavior

| Failure | Required behavior |
|---|---|
| Provider unavailable/timeout | Bounded retry per batch, then mark affected recipes pending and continue; report shows the gap. |
| Malformed/partial model output | One bounded retry, then pending/rejected; never partial-accept. |
| Run interrupted | Resume skips approved work; no duplicate provider calls for finished recipes. |
| Database unavailable | Abort the run before provider calls; staging snapshot unchanged. |
| Snapshot promoted with partial coverage | Allowed; report states counts; uncertain recipes cannot be confirmed matches. |
| Classifier version bump | New cache keys; old labels remain valid for old snapshots only. |

## Scalability

- Volume is ~thousands of recipes, run one-shot locally. Bounded batches and
  cache-key deduplication are enough; no worker container or queue is added.
  Revisit only if a full run takes impractical time on the demo machine.
- Reports are files plus database rows — no extra storage service.

## Operational signals

The run report is the signal: recipes total, approved, pending, rejected,
cache hits, and provider errors. No metrics pipeline is built for this demo.
