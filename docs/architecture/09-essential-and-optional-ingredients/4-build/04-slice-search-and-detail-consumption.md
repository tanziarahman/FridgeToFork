# Slice 4 — Search and Detail Consumption

**Risk:** High — the failure mode to prevent is request-time classification
creeping back into user-facing paths.

**Depends on:** Slice 3 and Gate 2.

## Behavior

Feature 4's ingredient search and Feature 7's detail page read saved labels
for the pinned snapshot via Feature 8's read boundary (the
`get_essential_optional` tool reads storage only). Fully approved recipes use
ESSENTIAL labels for confirmed matching and You have / You need. Recipes with
any missing, pending, or rejected label are uncertain: shown separately with
an explicit uncertainty label, never ranked as confirmed matches. No search
or detail request ever calls the classifier.

## Files it may touch

- Feature 8 read boundary for saved labels (owned by Feature 8).
- Feature 4 matching adapter and Feature 7 comparison sections, only to
  consume the agreed approved/uncertain outcomes.
- Contract tests asserting zero classifier calls on request paths.

Do not add classification calls, caches, or label inference to Features 4/7.

## Tests — errors first

1. Fully approved recipe: essential-missing counts against the match;
   optional-missing does not.
2. Pending/rejected/missing label on any ingredient: recipe is uncertain and
   excluded from confirmed matches.
3. Classifier fake's call count stays zero across search and detail requests.
4. Database failure is distinct from "unclassified" and from zero matches.
5. Detail page You have / You need matches the approved essential set.

## Done checklist

- [ ] Gate 2 recorded with Features 4/7.
- [ ] Confirmed-vs-uncertain is decided only from stored review states.
- [ ] Request paths contain no classifier/provider wiring.
- [ ] Focused and full Docker tests pass.
