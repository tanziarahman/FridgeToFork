# Slice 7 — Web Fallback and Permitted Cache

**Risk:** High — untrusted external content, SSRF, source rights, and provider
spend.

**Depends on:** Slices 3–6 and Gate 4.

## Behavior

When no local candidate qualifies for the active recipe/ingredient/nutrition
request, Feature 1's web tools search and return recipe-shaped results.
Feature 8 validates extracted fields and returns provenance to the app. A
web result is tagged **From the web**. If nutrition is requested, estimate it
with the existing USDA-backed code only when ingredient quantities, mappings,
and coverage pass the same quality gate. Otherwise leave nutrition unverified.
If there is no exact numeric match, show the closest measurable result as a
near-miss and identify the violated limit. Cache recipe content only after
source-specific reuse permission is recorded.

## Files it may touch

- Feature 1 web-tool integration contract; Feature 8 extraction-validation
  and permitted-cache modules under `src/recipe_data/web_recipes/`.
- Web-recipe cache schema with source URL, permission evidence/status,
  fetched/expiry timestamps, and extraction state.
- URL fetch boundary with HTTPS/public-address/redirect validation.
- App result view for “From the web,” estimate/unverified nutrition, and
  source attribution.
- Tests under `tests/recipe_data/web_recipes/` and browser end-to-end flows.

## Tests — errors first

1. Search timeout, quota failure, malformed page, or missing required recipe
   fields returns local near-misses or a clear no-reliable-result state.
2. Non-HTTPS, loopback/private/reserved/metadata IPs, redirect-to-private,
   disallowed ports, oversized responses, and redirect loops are rejected.
3. Embedded prompt-injection text in a web recipe cannot call tools, alter
   ranking, expose conversation context, or override trusted instructions.
4. Web content without recorded source-specific reuse permission is not
   persisted in the shared cache.
5. User-facing links come only from the validated search/extraction result;
   the LLM cannot invent them.
6. If nutrition is requested, insufficient ingredient quantities/mappings
   leave the value unverified and exclude it from hard-target matches.
7. A valid, permitted web recipe is shown with its source tag and attribution;
   allowed cache reuse respects expiry.

## Done checklist

- [ ] Gate 4 web provider and source/retention rules are recorded.
- [ ] Feature 1 owns web search/orchestration; Feature 8 only validates and
  stores structured data under policy.
- [ ] SSRF protections validate every redirect and DNS resolution.
- [ ] Prompt-injection and URL-validation tests pass in Docker.
- [ ] Persistent caching defaults to deny unless permission evidence exists.
- [ ] Nutrition estimates and near-misses are clearly distinguished from
  verified local hard matches.

