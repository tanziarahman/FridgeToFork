# Slice 4 — Preferences in Dish Search and Fallback

**Risk:** High — combines local search, strict preferences, source provenance,
and externally initiated fallback.

**Depends on:** Slice 2 and Gates 2–4. Do not enable provider-backed behavior
until the Feature 1/5/8 fallback trigger and provider budget contract agree
with F3-D11/F3-D19.

## Behavior

For a dish-name search, Feature 1 sends saved preferences and revision through
Feature 5 to Feature 8. Feature 8 applies the same strict/soft semantics as in
ingredient search and returns evidence that Feature 5 passes through to
Feature 6.

Web fallback is allowed only for the approved genuine local dish miss (no
plausible local dish candidate). A local candidate that fails a strict
preference does not by itself trigger web search. If fallback is otherwise
allowed, web candidates with unknown diet/calorie evidence may be displayed
only as unverified, never as satisfying a strict filter. Reuse existing
Feature 1 web orchestration and Feature 8 validation/cache policy; add no
provider or cache.

## Files it may touch

Logical boundaries, with exact paths frozen at Gate 0:

- Feature 1 existing typed dish-search orchestration to pass preferences and
  request generation.
- Feature 5 dish-search adapter to preserve the preference context and
  Feature 8 outcome.
- Feature 8 local/web-candidate validation and preference evaluation, owned by
  Feature 8.
- Feature 6 result contract/view only as needed to preserve source and
  unverified status.
- Contract/integration tests using fake local catalogue and web boundaries.

Do not add a Feature 3 web provider, separate cache, or a new fallback path.
Do not modify provider selection, source rights, or budget policy in this
slice.

## Tests — errors first

1. Missing/foreign conversation or stale request generation is rejected before
   local search or web dispatch.
2. Catalogue/database failure is not reported as “no plausible local dish.”
3. A local candidate that fails a preference does not trigger web fallback.
4. A genuine no-plausible-local-candidate outcome can enter the approved
   Feature 1/5 fallback path only after provider-budget admission.
5. Provider failure, zero web results, invalid extraction, and no reliable
   recipe remain distinct outcomes.
6. A web candidate with unknown diet/calorie evidence is not counted as a
   strict match and is marked unverified if displayed.
7. Web source attribution and permission/quality statuses are preserved;
   unpermitted/invalid content is not displayed or cached.
8. Preference evidence reaches Feature 6 unchanged; Feature 6 does not infer a
   match from raw values.

## Done checklist

- [ ] Gate 4 is closed and Feature 8's fallback draft agrees with F3-D11/F3-D19.
- [ ] Gates 2–3 are closed for both local and web candidate evidence.
- [ ] Feature 1 still owns web-tool orchestration and provider admission.
- [ ] Preference-only no-match cannot invoke web search.
- [ ] Local/web outcomes and quality states remain distinct.
- [ ] Contract/integration tests pass in Docker using fake providers.
