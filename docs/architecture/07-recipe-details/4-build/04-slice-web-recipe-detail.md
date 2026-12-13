# Slice 4 — Web Recipe Detail

**Risk:** Medium-high — source mix-ups or expired references could show the
wrong recipe under the wrong label.

**Depends on:** Slice 2 and Gate 1 (including Feature 6's F6-D11 transient
rule and Feature 8's cache/transient contract).

## Behavior

Selecting a **From the web** result resolves to Feature 8's permitted-cache
record or short-lived transient reference. A valid record opens the same
detail page tagged **From the web** with its source link and nutrition
statuses. An expired transient reference, unavailable cache, or unpermitted
source returns the user to the preserved results with a clear message — no
local recipe is ever substituted. Feature 7 creates no cache entry.

## Files it may touch

- Feature 7 detail resolution for web references and the source-tag section.
- Feature 8 permitted-cache/transient read boundary (owned by Feature 8).
- Contract/integration tests with fake cache/transient boundaries.

No provider changes, scraping, or cache writes in this slice.

## Tests — errors first

1. Foreign/stale handle or expired transient reference opens nothing and
   preserves the result list.
2. A web label never renders a local record and vice versa.
3. Unpermitted or invalid web content is not displayed as a recipe.
4. Cache/transient unavailability is distinct from a successful empty detail.
5. A valid web record opens with **From the web** tag, source link, steps,
   ingredients, and nutrition statuses.

## Done checklist

- [ ] Gate 1 closed for cache/transient references with Features 6/8.
- [ ] Feature 8 remains sole owner of web-record permission and storage.
- [ ] Expiry/failure paths return to preserved results.
- [ ] Focused and full Docker tests pass with fake boundaries.
