# Options and Decision

## Context

Ingredient search uses the prepared local catalogue and saved essential/
optional ingredient labels. Owner decisions require full matches first, then
partial matches ordered by fewer missing required ingredients and more of the
user's ingredients matched. Optional ingredients are never required. Unknown
user ingredients are reported; uncertain recipe labels are not treated as
confirmed matches.

## Option A — Feature 4 owns comparison and ranking (selected)

Feature 8 provides authoritative, snapshot-bound recipe data, ingredient
resolution, role labels, cuisine choices, and preference-filter evidence.
Feature 4 compares recognized user ingredients with required recipe
ingredients, ranks full and partial matches, and returns typed candidates to
Feature 6.

**Advantages:** Keeps data preparation and filtering beside the data owner,
while keeping the user-ingredient comparison and ranking in the feature that
owns that behavior. It avoids duplicating catalogue or classification rules.

**Trade-off:** Feature 4 depends on an agreed read contract from Feature 8 and
must preserve its snapshot and preference evidence.

## Option B — Feature 8 owns all ingredient matching and ranking

Feature 8 would resolve the user's list, compare it with recipe roles, and
return ranked candidates.

**Trade-off:** This puts the behavior in the data module even though the owner
decision assigns ingredient matching and missing-ingredient results to Feature
4; it also blurs the boundary with Feature 5's dish search.

## Option C — Feature 4 owns normalization and role classification

Feature 4 would normalize user terms and generate or store recipe roles itself.

**Trade-off:** This duplicates Feature 8's authoritative canonicalization and
Feature 9's offline classification policy, risking inconsistent labels.

## Decision

Use **Option A**, confirmed by the owner on 2026-12-23. Feature 8 prepares and
filters recipe data; Feature 4 performs the ingredient comparison and ranking;
Feature 6 displays results. These are modules in the existing application, not
new services. The exact in-process request/result contract must be agreed with
Features 1, 2, 3, 6, 8, and 9 before implementation.
