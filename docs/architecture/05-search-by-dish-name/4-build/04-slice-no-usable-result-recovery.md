# Slice 4 — No-Usable-Result Recovery

## Goal

Give the user a truthful, useful outcome when neither local lookup nor web
fallback yields a reliable recipe.

## Behavior

- Route provider zero-results, provider failure, invalid extraction, source
  permission denial, and budget exhaustion through one no-usable-web-result
  recovery path, preserving distinct status reasons.
- Keep eligible local near-misses and request similar dishes from Feature 8.
- Return only similar dishes that exist in the local catalogue.
- If neither near-misses nor similar dishes exist, return an explicit
  `NO_RELIABLE_RESULT` outcome.
- Feature 6 presents the source, near-miss, suggestion, pending, and no-result
  states. Feature 5 does not render result cards.
- Do not use the LLM to invent similar dishes, URLs, or recipe details.

## Files it may touch

Logical boundaries, exact paths frozen at Gate 0:

- Feature 1's existing outcome orchestration, including provider/cache statuses.
- Feature 8's similar-dish catalogue query; no new similarity service or
  matching algorithm unless separately approved.
- Feature 6's result/outcome presentation contract and components.
- `tests/integration/`, result-component tests, browser tests, and final
  evidence under `5-results/`.

Do not add a second fallback policy or duplicate Feature 8 catalogue logic.

## Tests — errors first

1. A provider failure, zero results, invalid extraction, and budget exhaustion
   preserve distinct machine-readable reasons while sharing recovery behavior.
2. Similarity lookup/database failure returns a bounded error; it never
   fabricates suggestions.
3. A suggested dish ID not present in the catalogue is rejected.
4. A pending/unknown provider or cache status is not shown as a final no-match
   or as a confirmed cached result.
5. With eligible near-misses and similar local dishes, Feature 6 receives both
   with source/status labels.
6. With no reliable candidate, the UI shows a clear no-reliable-result state.
7. Full browser journeys verify local hit, web hit, cache hit, invalid web
   extraction, provider failure, and no-reliable-result behavior.

## Done checklist

- [ ] No-usable web outcomes use one consistent local recovery path.
- [ ] Local near-misses and similar suggestions remain clearly distinct.
- [ ] Suggestions are backed by actual Feature 8 catalogue records.
- [ ] Feature 6 renders local/web/pending/no-result states without inventing
  content.
- [ ] Focused, full Docker suite, and browser journeys pass; evidence is saved
  under `5-results/`.

## Open items before execution

- Close Gates 3–5: agree outcome/source statuses, Feature 6 presentation,
  persistence, and approved stack/provider behavior.
- Independent design findings and owner answers must be recorded before
  approval.
- Design and plan approval are required before implementation.
