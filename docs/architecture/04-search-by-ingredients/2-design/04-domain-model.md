# Domain Model

The canonical in-process contract is implemented in
`src/fridge_to_fork/ingredient_search/contracts.py`; Feature 8 remains
authoritative for catalogue records and taxonomy. Feature 8 implements the
provider port in `catalog.py`.

## Request

`IngredientCatalogQuery` carries:

- one or more raw `ingredient_names`;
- either no `cuisine_id`/`cuisine_snapshot_version` (Any), or both values;
- normalized `PreferenceCriteria` (`diet`, optional
  `max_calories_per_serving`, optional `nutrition_goal`);
- the `preference_revision` and `search_generation` owned by Feature 1.

Authentication, account identity, and conversation ownership are trusted
application context, not client-supplied fields.

## Feature 8 catalogue response

`CatalogResponse` from Feature 8 provides:

- `status` and an optional `CatalogReason` distinguishing no-candidate,
  cuisine, preference, stale, and unavailable outcomes;
- `snapshot_version`, `recognized_ingredients` with raw/canonical names and
  provenance, and `unrecognized_ingredients`;
- snapshot-bound `candidates`, each with stable recipe identity, saved role
  assignments/review status, preference evidence, and provenance.

`Feature8CatalogPort.query_ingredient_candidates(query)` is the provider
boundary. Feature 8 must implement this typed shape before end-to-end
integration; it must not expose storage rows directly.

## Feature 4 result

Each candidate includes:

- stable opaque candidate identity and snapshot version;
- `match_status`: `FULL`, `PARTIAL`, or `UNCERTAIN_ROLE`;
- the matched user ingredients and missing essential ingredients, when
  applicable;
- explicit `display_group`: `RELIABLE` for approved full/partial matches or
  `OTHER_POSSIBILITIES` for uncertain roles;
- unchanged Feature 8 preference evidence and provenance;
- stable rank assigned by Feature 4.

Feature 4 does not return web candidates, rewrite preference evidence, or
provide a selection handle. Feature 1/6 owns selection-handle resolution.
The current contract carries soft-goal status/provenance but not a comparable
ordering value. Feature 4 preserves that evidence and ranks by ingredient fit;
soft-goal ordering needs an agreed Feature 8 evidence field and cannot outrank
the owner-defined ingredient-fit dimensions.

## Outcomes and invariants

- Use the shared tool/result status vocabulary where possible:
  `SUCCESS`, `NO_MATCH`, `VALIDATION_ERROR`, `UNAUTHORIZED`, `UNAVAILABLE`, and
  `STALE`. A correction-needed outcome is a bounded validation result with a
  stable reason code.
- A `FULL` match means every essential ingredient is present in the recognized
  user list. Optional ingredients do not count as required or missing.
- A `PARTIAL` match has at least one essential ingredient present and at least
  one missing. Its missing list contains essential ingredients only.
- An uncertain role never qualifies as a confirmed full/partial match.
- A recipe with no essential-role entries is not an ingredient match.
- A stale cuisine or snapshot reference is rejected; it is not silently
  reinterpreted against a new snapshot.
- Feature 6 preserves Feature 4's ranking and displays Feature 8's preference
  evidence without inference.
