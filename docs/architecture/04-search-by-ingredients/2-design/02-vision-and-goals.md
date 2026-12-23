# Vision and Goals

## Vision

Help a signed-in user find local recipes that use ingredients they already
have, while making missing ingredients, uncertain classifications, applied
filters, and no-match outcomes clear.

## Goals

- Match against the active validated recipe snapshot and approved
  essential/optional labels.
- Rank full matches before partial matches, using the owner-confirmed order.
- Identify unrecognized user ingredients and required ingredients still
  missing from each partial match.
- Respect the selected cuisine and Feature 8's preference eligibility/evidence.
- Ask before broadening cuisine; never broaden or relax filters silently.
- Return typed candidates and status to Feature 6 without re-ranking in the UI.

## Non-goals

- Web search or web-recipe fallback for the ingredient path.
- Recipe-data import, canonicalization policy, cuisine eligibility policy, or
  ingredient-role classification; these belong to Feature 8/9.
- Preference definition or relaxation policy; these belong to Feature 3.
- Result cards, recipe details, authentication, conversation persistence, or a
  separate service/database.
- Production SLOs, backup/restore infrastructure, or production readiness.

## Success

For a valid signed-in ingredient request, the application either returns
ordered local candidates with accurate full/partial/uncertain status and
missing-required details, or returns a distinct correction, no-match, stale
catalogue, or unavailable outcome. It never presents an uncertain candidate as
a confirmed match or an operational failure as an empty successful search.
