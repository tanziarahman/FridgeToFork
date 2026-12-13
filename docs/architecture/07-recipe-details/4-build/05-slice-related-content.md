# Slice 5 — Related Content

**Risk:** Low — optional decoration; main risk is invented links or a broken
core page.

**Depends on:** Slice 2 and Gate 3.

## Behavior

After the core detail renders, Feature 7 asks Feature 1's web tools for
related articles and videos about the displayed recipe and appends a
**Learn more** section with at most two of each. Only validated tool-returned
URLs with titles are shown. Any failure, empty result, or invalid link simply
omits the section; the recipe page is unaffected. The language model never
supplies a link.

## Files it may touch

- Feature 7 related-content section and its loading/omitted states.
- Feature 1 web-tool adapters (`find_articles`, `find_videos`) only as needed
  to expose the agreed bounded result shape.
- Component/integration tests with fake web tools; final browser journey.

No new provider integration or link storage in this slice.

## Tests — errors first

1. Invalid, non-https, or oversized tool URLs are dropped, never rendered.
2. More than two results per type are capped; duplicates collapse.
3. Tool failure/empty/invalid-only results omit Learn more with the core page
   intact.
4. A model-suggested URL cannot reach the page (links exist only from tool
   results).

## Done checklist

- [ ] Gate 3 recorded (tools faked in tests; live wiring optional for demo).
- [ ] Cap and URL validation enforced in Feature 7.
- [ ] Core detail renders before and independently of related content.
- [ ] Final browser journeys (local, ingredient, web, stale) pass; evidence
  recorded under `5-results/`.
