# Domain Model

This is a logical contract, not a physical database schema or
language-specific type definition. Feature 1 owns persistence; Feature 3 owns
the meaning and validation of these values.

## `ConversationPreferences`

| Field | Logical value | Meaning |
|---|---|---|
| `diet` | `ANY`, `VEGETARIAN`, `NON_VEGETARIAN` | Strict recipe-diet filter; `ANY` means no diet constraint. |
| `max_calories_per_serving` | Whole number from 1 through 5,000 kcal or absent | Strict numeric calorie ceiling per serving. |
| `nutrition_goal` | `HIGH_PROTEIN`, `LOW_CARB`, `LOW_FAT`, or absent | One soft ranking goal. It does not exclude candidates by itself. |
| `revision` | Monotonic logical revision or equivalent | Detects stale preference updates; increment it atomically with the update. |

Preferences are scoped to one conversation and one owning account. They are
restored when that conversation is reopened. A new conversation starts with
`diet=ANY` and no calorie limit or nutrition goal. They are not account-wide.

## Updates

`PreferenceUpdate` is a partial update to one or more fields:

- A provided field replaces that field's current value.
- Omitted fields remain unchanged.
- An explicit clear operation resets a field to its no-constraint value.
- The update is authorized against the active conversation by Feature 1.
- A confirmed user edit is persisted to that conversation before a new search
  is dispatched.
- A filter relaxation changes the current conversation preference only after
  the user chooses it; a suggested calorie value also requires confirmation.
- Persist by atomically comparing the expected revision and storing the merged
  values with the next revision. A stale revision must not overwrite newer
  fields.

The exact transport representation for an explicit clear and revision token
must be agreed in the Feature 1/3 contract. An explicit clear is distinct from
an omitted field. Feature 1 owns search-generation state; Feature 3 does not
introduce a separate search generation.

## Search handoff

`PreferenceSearchContext` contains the normalized preference set and its
revision. It is passed alongside, not embedded in, the user's raw free-form
prompt.

Feature 3 defines only the normalized preference input and its strict-versus-
soft semantics. Feature 8 owns recipe candidate evaluation and its evidence
schema. Features 4/5 pass that evidence through to Feature 1/6 without
reinterpreting it. The exact cross-feature fields and transport remain an
explicit contract decision in F3-D18. The contract must distinguish
calculation/provenance (for example, measured versus calculated estimate) from
quality-gate eligibility; the strict-calorie predicate remains open in F3-D23.

## Candidate semantics

- Apply strict diet and calorie filters before displaying a result as satisfying
  those filters.
- Under the currently confirmed rule, a value classified as estimated does not
  count as meeting a hard maximum. F3-D23 must resolve how that rule applies to
  Feature 8's quality-gated calculated values, which are still described as
  estimates.
- An unknown diet classification does not count as meeting a selected diet.
- Unknown/estimated candidates may be displayed separately as unverified where
  the search/display contract permits; they are not strict matches.
- A web candidate is subject to the same preference-evidence rules as a local
  candidate. Web fallback is not triggered solely by a preference mismatch.
- For a soft goal, compare reliable per-serving nutrition values only. A
  candidate with missing/estimated data may remain eligible if it independently
  satisfies strict filters, but it receives no goal-match claim and ranks after
  comparable candidates with reliable data.
- Ingredient-fit or dish relevance remains ahead of the soft-goal ordering.
- No fixed “high protein”, “low carb”, or “low fat” pass/fail threshold is
  introduced.

## Persistence

- Store the current preference set with its conversation through Feature 1's
  existing application data boundary.
- Do not create a Feature 3-owned database, account profile preference record,
  search-history store, or web cache.
- Conversation deletion must remove its preference state under Feature 1's
  existing ownership and deletion rules.
