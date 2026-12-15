# Vision and Goals

## Vision

Every recipe in the catalogue carries a trustworthy answer to "what can I not
leave out?" — computed once, saved, and reused by every search.

## Goals

- Label each canonical ingredient of each recipe ESSENTIAL or OPTIONAL, once,
  offline, tied to the recipe's snapshot version.
- Save provenance with every label: method, model/prompt version, confidence,
  review state, and run identity.
- Keep uncertain labels visibly uncertain: they never establish a confirmed
  ingredient match.
- Make re-runs cheap and safe: dry-run counts first, cache reuse across
  snapshots, resumable batches, and no re-classification of unchanged recipes.
- Give the operator a simple review path for uncertain labels, with no UI.

## Non-goals

- Request-time classification of any kind.
- A review web UI, annotation tooling, or multi-reviewer workflow.
- Quantity-based heuristics as the classifier (grams cannot tell a garnish
  from a core ingredient).
- Nutrition, diet, substitution, or preference logic — other features own
  those; this feature only supplies the essential/optional flag.
- Production concerns: provider SLAs, spend accounting beyond a dry-run
  count, and backup/restore design.

## Anti-goals

- Do not silently accept malformed, partial, or low-confidence model output.
- Do not let an unapproved label rank a recipe as a confirmed match.
- Do not send user data, chat content, or credentials to the classifier.
