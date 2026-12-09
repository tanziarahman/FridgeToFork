# Domain Model

This is a logical contract, not a physical database schema or a language-specific
type definition.

## Concepts

### Search path

`SearchPath` has exactly two values:

- `RECIPE_NAME`
- `INGREDIENTS`

### Search-start request

Use a discriminated union so an invalid combination of path-specific fields
cannot be represented:

```text
SearchStartRequest =
  RecipeNameRequest {
    kind: RECIPE_NAME
    recipe_name: non-empty text
  }
  | IngredientSearchRequest {
    kind: INGREDIENTS
    ingredient_names: one or more names
    cuisine: optional supported cuisine
    cuisine_catalog_version: required when cuisine is selected
  }
```

Ingredient quantities are not part of this feature's request. **Any** means no
cuisine restriction and does not require a cuisine version.

The authenticated session and active conversation are passed separately through
Feature 1's trusted application context; they are not user-controlled request
fields. Every recipe search requires a signed-in account under Feature 1's
approved policy.

### Submission metadata

- Every submit action has a required stable `idempotency_key`, scoped by the
  verified account, conversation, and operation. Retries reuse it; a new search
  gets a new key.
- A `correlation_id` is separate observability metadata and is never used for
  deduplication.
- The exact durable location/retention for idempotency state follows the
  conversation-persistence decision. Do not introduce a new search table by
  default.

## UI state and persistence

- Before submission, the selected path and field values are draft UI state.
- The path selection is confirmed before its input form is shown. Returning to
  path selection allows a different choice before submission; changing paths
  clears the path-specific text input. The recommended simple behavior is to
  clear the entire ingredient-path draft, including cuisine, when leaving that
  path; owner confirmation remains pending.
- On submission, the UI sends a `SearchStartRequest` and idempotency key to
  Feature 1's application orchestrator.
- Unsent drafts are not stored server-side. Whether the submitted request is
  recorded as a conversation turn and how that write is ordered with search
  handoff remain open owner decisions.
- Feature 1 remains the sole owner of conversation writes. Feature 2 does not
  add a conversation handler or search table.
- Recipe catalog records are read through Feature 8; Feature 2 does not mutate
  them.

## Validation and normalization

- Trim surrounding whitespace from the recipe name and each ingredient entry.
- Split ingredient input on commas; ignore empty entries created by repeated
  commas or surrounding whitespace.
- Require a non-empty recipe name or at least one non-empty ingredient.
- Feature 8's catalogue boundary is authoritative for eligible cuisine
  options and server-side validation. Feature 2 displays returned choices and
  does not duplicate cuisine/count rules.
- Cuisine choices include the active catalogue snapshot version. If that
  version changes before a selected cuisine is submitted, reject with a stale
  option error, refresh the list, and retain the ingredient text.
- Require a stable idempotency key for each submit action. A retry of that
  action reuses the same key; a new user-initiated search gets a new key.
- Use a separate correlation ID for logs/trace linkage; never treat it as an
  idempotency key.
- Do not infer recipe intent, quantities, allergies, or preferences here.
- Repeat validation in the Feature 1 application boundary; client-side validation is
  usability, not a trust boundary.

## Invariants

1. One request represents exactly one selected path.
2. A recipe-name request contains no cuisine or ingredient list.
3. An ingredient request has at least one ingredient name; cuisine is optional.
4. `Any` is represented as no cuisine restriction at the application boundary.
5. The submitted request contains no client-authoritative account or owner ID.
6. A specific cuisine is validated against the catalogue version that supplied
    the choice.
7. Repeating a submission with the same idempotency key cannot create a second
    logical request or conversation turn.
8. Failed validation or failed handoff is never recorded or presented as a
    successful search.
