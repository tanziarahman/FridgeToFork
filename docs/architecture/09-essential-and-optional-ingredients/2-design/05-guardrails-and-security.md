# Guardrails and Security

Kept deliberately light for a non-production demo; the emphasis is on not
letting model output silently become catalogue truth.

## Output validation (the core guardrail)

- Accept output only if it labels every input ingredient exactly once, with
  roles from the ESSENTIAL/OPTIONAL enum and in-range confidence.
- One bounded retry for malformed output; after that the recipe goes to the
  review queue untouched. Partial or repaired-by-guess output is never
  accepted.
- Confidence cannot promote itself past the gate: below-threshold labels stay
  pending/rejected regardless of how plausible they read.

## Provider and data boundaries

- Send only the dish name and canonical ingredient names. No user data, chat
  content, credentials, file paths, or source URLs leave the data-prep job.
- The classifier key exists only in the `data-prep` environment. It is never
  in the app container, images, reports, or the UI.
- Treat classifier output as untrusted data: it can only fill the label
  fields, never instruct the application, select tools, or alter snapshots.
- Tests use a fake classifier; no live provider or real key is needed to pass
  the suite.

## Catalogue integrity

- Labels bind to one snapshot version and are immutable once promoted.
- Manual review records who/what/when at demo scale (method plus run ID);
  bulk imports of review decisions must reference existing pending items.
- A recipe with any non-approved label is uncertain for confirmed matching;
  consumers must not infer missing labels from quantities or names.

## Cost guardrail (demo scale)

- Dry-run counts are shown before any live call; batches are bounded and
  resumable; cache-key reuse prevents paying twice for identical recipes.
