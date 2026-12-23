# Feature 4 Owner Decisions

## Status

The decisions below were confirmed by the owner during discovery. Where the
owner accepted a recommendation without giving an additional rationale, that
is stated explicitly rather than inventing a reason.

### F4-D01 — Full and partial matches

**Question:** Should search show partial matches as well as complete matches?

**Owner answer:** Yes. Show both, with complete matches first. Rank partial
matches by fewer missing required ingredients, then by more of the user's
ingredients matched.

**Reason:** The owner accepted the recommended behavior; no additional reason
was stated.

### F4-D02 — Required versus optional ingredients

**Question:** Should matching use required/main ingredients and treat optional
ingredients as non-required?

**Owner answer:** Yes.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D03 — No-match filter behavior

**Question:** If the selected cuisine/filter returns no matches, should the
application broaden it automatically or ask first?

**Owner answer:** Ask before broadening. If the user declines, keep the current
filters, show that there are no matches, and let them edit the search.

**Reason:** The owner selected ask-first behavior; no additional reason was
stated.

### F4-D04 — Unrecognized ingredients

**Question:** What should happen if an entered ingredient is not recognized?

**Owner answer:** Continue with recognized ingredients and identify the
unrecognized ones. If none are recognized, ask the user to correct the input
instead of showing “no matches.”

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D05 — Classification timing

**Question:** Should missing required/optional labels be generated during a
user search or prepared beforehand?

**Owner answer:** Prepare and save the labels before the search; do not classify
at request time.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D06 — Uncertain classifications

**Question:** Should recipes with uncertain required/optional labels be hidden
or shown separately?

**Owner answer:** Show them separately with an explicit uncertainty label; do
not rank them as confirmed matches.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D07 — Preference-filter scope

**Question:** Should Feature 4 include diet/nutrition preferences or focus on
ingredient and cuisine matching?

**Owner answer:** Ingredient and cuisine matching only. Preference filters
belong to Feature 3.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D08 — Results presentation boundary

**Question:** Should Feature 4 render result cards or return candidates for
Feature 6 to display?

**Owner answer:** Return ranked matches and missing-ingredient details to
Feature 6.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F4-D09 — Ingredient-path web fallback

**Question:** Should an ingredient search fall back to web recipes when the
local catalogue has no match?

**Owner answer:** Follow the current flowchart: keep ingredient search on the
local catalogue; web fallback belongs to the dish-name path.

**Reason:** The flowchart distinguishes the ingredient no-match path from the
dish-name web-fallback path. This is recorded as existing scope, not as a new
owner choice.

### F4-D10 — Feature ownership and responsibility split

**Question:** Which feature owns catalogue preparation, ingredient comparison,
and result presentation?

**Owner answer:** Feature 8 prepares and filters authoritative recipe data.
Feature 4 compares the user's recognized ingredients with saved recipe roles
and ranks full/partial matches. Feature 6 displays the returned candidates.

**Reason:** Keep data and preference eligibility with the data owner, ingredient
fit with the ingredient-search feature, and presentation with the results
feature. These remain modules in the shared application.

**Date:** 2026-12-23.

## Implementation default — Stable ranking tie-break

Use the stable source recipe identity (`source_srno`) in ascending order as the
final tie-break after full/partial status, missing-essential count, and
matched-user-ingredient count.

**Rationale:** This is a deterministic implementation detail from the approved
plan; it does not invent a relevance difference.

## Design and plan approval

The owner approved the Feature 4 design and build roadmap on 2026-12-23.
Implementation remains gated on the cross-feature contracts listed in the
design and roadmap.

## Open items at this planning checkpoint

- Feature 8 must provide the authoritative ingredient normalization,
  classification/review, cuisine-option, preference-evidence, and
  snapshot-version contracts.
- The existing flowchart PNG is stale; the Mermaid workflow in the draft design
  is the current text source of behavior.
- Close the Feature 8/9 and Feature 2/3/6 contracts before their dependent
  implementation slices.
- Discovery decisions alone do not authorize bypassing those gates.
