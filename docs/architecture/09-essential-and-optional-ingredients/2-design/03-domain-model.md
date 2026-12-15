# Domain Model

This is a logical contract extending Feature 8's `IngredientRole` record, not
a physical schema or language-specific type.

## Canonical vocabulary

- `ESSENTIAL` — required/main: the dish is not itself without it.
- `OPTIONAL` — garnish, finishing, or easily-omitted ingredient.
- Older documents' "required" and "main" mean ESSENTIAL; "optional" is
  unchanged. No third role exists in this version.

## `IngredientRole` (saved label)

| Field | Meaning | Rule |
|---|---|---|
| `snapshot_version` | Catalogue snapshot the label belongs to | Required; labels never float across snapshots |
| `recipe_id` | Stable source identity (`Srno`) | Required; never keyed by title |
| `canonical_name` | Feature 8 canonical ingredient | Required; must match a parsed ingredient line of the recipe |
| `role` | `ESSENTIAL` or `OPTIONAL` | Required |
| `confidence` | Classifier confidence for this label | Required for model labels; absent only for manual review labels |
| `method` | `llm` or `manual_review` | Required provenance |
| `classifier_version` | Model + prompt version identifier | Required for `llm`; makes reruns reproducible |
| `review_status` | `approved`, `pending_review`, or `rejected` | Only `approved` may support a confirmed match |
| `run_id` | Classification batch/run that produced it | Required for audit/resume |
| `cache_key` | Recipe-signature key the label was derived from | Reused across snapshots when identical |

## Classifier input/output

Input per recipe: dish name and the ordered canonical ingredient lines (names
only — no quantities, users, or chat).

Output contract: exactly one `{canonical_name, role, confidence}` entry per
input ingredient — no duplicates, no extras, no omissions, roles from the
enum above, confidence within its documented range. Anything else is
structurally invalid (F9-D05).

## Confidence gate (planner defaults, F9-D04)

| Confidence | Outcome |
|---|---|
| ≥ 0.85 | `approved` |
| 0.60 – 0.84 | `pending_review` (visible in report; not usable as confirmed) |
| < 0.60, or invalid after one retry | `rejected`/`needs_review` (not usable) |

A recipe is **fully classified** only when every ingredient line has an
`approved` label. Anything else makes the recipe uncertain for matching.

## Cache key

`cache_key = hash(classifier_version, normalised dish name, ordered canonical
ingredient names)`. A new snapshot reuses cached labels whose key matches,
writing fresh snapshot-bound rows that reference the original run. Changing
the model, prompt, parsing, or ingredient list changes the key and must
reclassify.

## Invariants

1. Labels are written only by data-prep runs against an identified snapshot.
2. No label is ever produced during a user search or detail request.
3. Invalid or low-confidence output never becomes `approved` silently.
4. Manual review can approve or reject a pending label; it cannot approve a
   label for an ingredient that is not in the recipe.
5. Promoted snapshots are immutable: corrections land in a new snapshot/run,
   never by editing old rows.
